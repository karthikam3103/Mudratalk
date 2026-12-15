import base64
import csv
import hashlib
import hmac
import io
import json
import os
import secrets
import sqlite3
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
import requests

try:
    import edge_tts
except ImportError:
    edge_tts = None

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:
    psycopg = None
    dict_row = None

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("MUDRATALK_DB_PATH", str(BASE_DIR / "mudratalk.db")))
SECRET_FILE = BASE_DIR / ".auth_secret"
RAW_DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
DATABASE_URL = (
    RAW_DATABASE_URL.replace("postgres://", "postgresql://", 1)
    if RAW_DATABASE_URL.startswith("postgres://")
    else RAW_DATABASE_URL
)
USE_POSTGRES = bool(DATABASE_URL)

TOKEN_EXPIRE_SECONDS = 60 * 60 * 24 * 7  # 7 days
TOTAL_LIBRARY_MUDRAS = 52
_CACHED_SECRET_KEY: Optional[str] = None

security = HTTPBearer(auto_error=False)
router = APIRouter(prefix="/api", tags=["Auth & Reports"])


class _DBConnectionWrapper:
    """Uniform context-managed DB connection wrapper supporting SQLite and PostgreSQL."""

    def __init__(self, conn, is_postgres: bool):
        self._conn = conn
        self.is_postgres = is_postgres

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            self._conn.rollback()
        self._conn.close()

    def _prepare_sql(self, sql: str) -> str:
        if self.is_postgres:
            return sql.replace("?", "%s")
        return sql

    def execute(self, sql: str, params: tuple = ()):
        return self._conn.execute(self._prepare_sql(sql), params)

    def insert_returning_id(self, sql: str, params: tuple = ()) -> int:
        if self.is_postgres:
            row = self._conn.execute(self._prepare_sql(f"{sql.rstrip()} RETURNING id"), params).fetchone()
            return int(row["id"])
        cursor = self._conn.execute(sql, params)
        return int(cursor.lastrowid)

    def commit(self):
        self._conn.commit()


# --------------------------------------------------
# SECRET KEY & PASSWORD HASHING
# --------------------------------------------------

def get_secret_key() -> str:
    global _CACHED_SECRET_KEY
    env_key = os.getenv("MUDRATALK_SECRET_KEY")
    if env_key:
        return env_key
    if _CACHED_SECRET_KEY:
        return _CACHED_SECRET_KEY

    if USE_POSTGRES:
        try:
            with get_db() as conn:
                row = conn.execute(
                    "SELECT setting_value FROM app_settings WHERE setting_key = ?",
                    ("jwt_secret",),
                ).fetchone()
                if row and row.get("setting_value"):
                    _CACHED_SECRET_KEY = str(row["setting_value"]).strip()
                    return _CACHED_SECRET_KEY
                generated = secrets.token_hex(32)
                conn.execute(
                    "INSERT INTO app_settings (setting_key, setting_value) VALUES (?, ?) "
                    "ON CONFLICT (setting_key) DO NOTHING",
                    ("jwt_secret", generated),
                )
                conn.commit()
                row = conn.execute(
                    "SELECT setting_value FROM app_settings WHERE setting_key = ?",
                    ("jwt_secret",),
                ).fetchone()
                _CACHED_SECRET_KEY = str(row["setting_value"]).strip() if row else generated
                return _CACHED_SECRET_KEY
        except Exception:
            pass

    if SECRET_FILE.exists():
        _CACHED_SECRET_KEY = SECRET_FILE.read_text(encoding="utf-8").strip()
        return _CACHED_SECRET_KEY
    generated = secrets.token_hex(32)
    SECRET_FILE.write_text(generated, encoding="utf-8")
    _CACHED_SECRET_KEY = generated
    return generated


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000)
    return f"{salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, expected_hex = stored_hash.split("$", 1)
    except ValueError:
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000)
    return hmac.compare_digest(dk.hex(), expected_hex)


# --------------------------------------------------
# JWT TOKEN HELPERS (HS256)
# --------------------------------------------------

def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_access_token(user_id: int, role: str) -> str:
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
    payload = _b64url_encode(
        json.dumps({
            "sub": str(user_id),
            "role": role,
            "exp": int(time.time()) + TOKEN_EXPIRE_SECONDS,
        }).encode("utf-8")
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = hmac.new(get_secret_key().encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> dict:
    try:
        header_b64, payload_b64, sig_b64 = token.split(".")
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected_sig = hmac.new(get_secret_key().encode("utf-8"), signing_input, hashlib.sha256).digest()
        if not hmac.compare_digest(expected_sig, _b64url_decode(sig_b64)):
            raise ValueError("Invalid signature")
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            raise ValueError("Token expired")
        return payload
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired login session. Please sign in again.",
        )


# --------------------------------------------------
# DATABASE SETUP
# --------------------------------------------------

def get_db() -> _DBConnectionWrapper:
    if USE_POSTGRES:
        if psycopg is None:
            raise RuntimeError("DATABASE_URL is set, but psycopg is not installed.")
        conn = psycopg.connect(DATABASE_URL, row_factory=dict_row)
        return _DBConnectionWrapper(conn, is_postgres=True)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return _DBConnectionWrapper(conn, is_postgres=False)


def init_db():
    with get_db() as conn:
        id_col = "SERIAL PRIMARY KEY" if conn.is_postgres else "INTEGER PRIMARY KEY AUTOINCREMENT"
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS app_settings (
                setting_key TEXT PRIMARY KEY,
                setting_value TEXT NOT NULL
            )
            """
        )
        conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS users (
                id {id_col},
                full_name TEXT NOT NULL,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('student', 'admin', 'super_admin')),
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS mudra_progress (
                id {id_col},
                user_id INTEGER NOT NULL,
                mudra_name TEXT NOT NULL,
                mudra_group TEXT NOT NULL DEFAULT 'Asamyuta',
                accuracy REAL NOT NULL DEFAULT 0.0,
                mode TEXT NOT NULL DEFAULT 'camera',
                practiced_date TEXT NOT NULL,
                practiced_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_progress_user_date ON mudra_progress(user_id, practiced_date)"
        )

        # Seed one default Super Admin only if none exists yet
        existing_super = conn.execute(
            "SELECT id FROM users WHERE role = 'super_admin' LIMIT 1"
        ).fetchone()
        if not existing_super:
            default_username = os.getenv("MUDRATALK_SUPERADMIN_USERNAME", "superadmin").strip().lower()
            default_pass = os.getenv("MUDRATALK_SUPERADMIN_PASSWORD", "SuperAdmin@123")
            conn.execute(
                """
                INSERT INTO users (full_name, username, password_hash, role, is_active, created_at)
                VALUES (?, ?, ?, 'super_admin', 1, ?)
                """,
                (
                    "Super Admin",
                    default_username,
                    hash_password(default_pass),
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )
        conn.commit()


# --------------------------------------------------
# PYDANTIC SCHEMAS
# --------------------------------------------------

class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=60)
    password: str = Field(..., min_length=1, max_length=128)


class LogProgressRequest(BaseModel):
    mudra_name: str = Field(..., min_length=1, max_length=80)
    mudra_group: Literal["Asamyuta", "Samyuta"] = "Asamyuta"
    accuracy: float = Field(default=100.0, ge=0.0, le=100.0)
    mode: Literal["camera", "upload", "study"] = "camera"


class CreateUserBySuperAdminRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=80)
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6, max_length=128)
    role: Literal["student", "admin", "super_admin"] = "student"


class UpdateUserBySuperAdminRequest(BaseModel):
    role: Optional[Literal["student", "admin", "super_admin"]] = None
    is_active: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=6, max_length=128)


# --------------------------------------------------
# AUTH DEPENDENCIES
# --------------------------------------------------

def _sanitize_user(row) -> dict:
    return {
        "id": row["id"],
        "full_name": row["full_name"],
        "username": row["username"],
        "role": row["role"],
        "is_active": bool(row["is_active"]),
        "created_at": row["created_at"],
    }


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> dict:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please log in.",
        )
    payload = decode_access_token(credentials.credentials)
    user_id = int(payload["sub"])

    with get_db() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found.")
    if not row["is_active"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled.")
    return _sanitize_user(row)


def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if user["role"] not in ("admin", "super_admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required.")
    return user


def require_super_admin(user: dict = Depends(get_current_user)) -> dict:
    if user["role"] != "super_admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Super Admin access required.")
    return user


# --------------------------------------------------
# REPORT BUILDER HELPER
# --------------------------------------------------

def _calculate_streak(distinct_dates: list[str]) -> int:
    if not distinct_dates:
        return 0
    date_set = set(distinct_dates)
    today = date.today()
    cursor = today if today.isoformat() in date_set else (today - timedelta(days=1))
    streak = 0
    while cursor.isoformat() in date_set:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


def build_student_report(user_id: int, date_filter: str = "all") -> dict:
    today_str = date.today().isoformat()
    seven_days_ago = (date.today() - timedelta(days=6)).isoformat()

    with get_db() as conn:
        user_row = conn.execute(
            "SELECT id, full_name, username, role, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        if not user_row:
            raise HTTPException(status_code=404, detail="Student not found.")

        all_logs = conn.execute(
            """
            SELECT id, mudra_name, mudra_group, accuracy, mode, practiced_date, practiced_at
            FROM mudra_progress
            WHERE user_id = ?
            ORDER BY practiced_at DESC
            """,
            (user_id,),
        ).fetchall()

    today_logs = []
    filtered_logs = []
    distinct_dates = []
    unique_mudras = set()
    mudra_stats = {}

    for row in all_logs:
        item = dict(row)
        p_date = item["practiced_date"]
        distinct_dates.append(p_date)
        unique_mudras.add(item["mudra_name"])

        if p_date == today_str:
            today_logs.append(item)

        include = (
            date_filter == "all"
            or (date_filter == "today" and p_date == today_str)
            or (date_filter == "7days" and p_date >= seven_days_ago)
            or (date_filter == "past" and p_date < today_str)
        )
        if include:
            filtered_logs.append(item)

        name = item["mudra_name"]
        if name not in mudra_stats:
            mudra_stats[name] = {
                "mudra_name": name,
                "mudra_group": item["mudra_group"],
                "attempts": 0,
                "best_accuracy": 0.0,
                "first_learned": p_date,
                "last_practiced": p_date,
            }
        stat = mudra_stats[name]
        stat["attempts"] += 1
        stat["best_accuracy"] = max(stat["best_accuracy"], round(float(item["accuracy"]), 1))
        stat["first_learned"] = min(stat["first_learned"], p_date)
        stat["last_practiced"] = max(stat["last_practiced"], p_date)

    grouped_by_date: dict[str, list[dict]] = {}
    for item in filtered_logs:
        grouped_by_date.setdefault(item["practiced_date"], []).append(item)

    avg_accuracy = (
        round(sum(float(r["accuracy"]) for r in all_logs) / len(all_logs), 1)
        if all_logs
        else 0.0
    )

    return {
        "student": dict(user_row),
        "summary": {
            "today_date": today_str,
            "learned_today_count": len({r["mudra_name"] for r in today_logs}),
            "today_sessions": len(today_logs),
            "total_unique_mudras": len(unique_mudras),
            "total_possible_mudras": TOTAL_LIBRARY_MUDRAS,
            "total_sessions": len(all_logs),
            "avg_accuracy": avg_accuracy,
            "streak_days": _calculate_streak(distinct_dates),
        },
        "today_logs": today_logs,
        "history_by_date": [
            {"date": d, "entries": entries}
            for d, entries in grouped_by_date.items()
        ],
        "mudra_mastery": sorted(
            mudra_stats.values(),
            key=lambda x: (x["last_practiced"], x["best_accuracy"]),
            reverse=True,
        ),
    }


# --------------------------------------------------
# AUTH ROUTES (NO PUBLIC SIGNUP — SUPER ADMIN ONLY CREATES USERS)
# --------------------------------------------------

@router.post("/auth/login")
def login(body: LoginRequest):
    username = body.username.strip().lstrip("@").lower()
    with get_db() as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()

    if not row or not verify_password(body.password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="Incorrect username or password.")
    if not row["is_active"]:
        raise HTTPException(status_code=403, detail="This account has been disabled.")

    token = create_access_token(row["id"], row["role"])
    return {"access_token": token, "token_type": "bearer", "user": _sanitize_user(row)}


@router.get("/auth/me")
def get_me(user: dict = Depends(get_current_user)):
    return {"user": user}


# --------------------------------------------------
# STUDENT PROGRESS & REPORT ROUTES
# --------------------------------------------------

@router.post("/progress/log")
def log_mudra_progress(body: LogProgressRequest, user: dict = Depends(get_current_user)):
    now = datetime.now()
    today_str = now.date().isoformat()
    now_iso = now.isoformat(timespec="seconds")

    with get_db() as conn:
        recent = conn.execute(
            """
            SELECT id, practiced_at FROM mudra_progress
            WHERE user_id = ? AND mudra_name = ? AND mode = ? AND practiced_date = ?
            ORDER BY id DESC LIMIT 1
            """,
            (user["id"], body.mudra_name.strip(), body.mode, today_str),
        ).fetchone()

        if recent:
            last_dt = datetime.fromisoformat(recent["practiced_at"])
            if (now - last_dt).total_seconds() < 60:
                return {"saved": False, "reason": "Recently logged", "id": recent["id"]}

        new_id = conn.insert_returning_id(
            """
            INSERT INTO mudra_progress (user_id, mudra_name, mudra_group, accuracy, mode, practiced_date, practiced_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user["id"],
                body.mudra_name.strip(),
                body.mudra_group,
                round(float(body.accuracy), 1),
                body.mode,
                today_str,
                now_iso,
            ),
        )
        conn.commit()

    return {"saved": True, "id": new_id, "practiced_date": today_str}


@router.delete("/progress/today")
def unlearn_mudra_today(
    mudra_name: str = Query(..., min_length=1, max_length=80),
    user: dict = Depends(get_current_user),
):
    today_str = date.today().isoformat()
    clean_name = mudra_name.strip()
    with get_db() as conn:
        cursor = conn.execute(
            """
            DELETE FROM mudra_progress
            WHERE user_id = ? AND LOWER(mudra_name) = LOWER(?) AND practiced_date = ?
            """,
            (user["id"], clean_name, today_str),
        )
        conn.commit()
        deleted = cursor.rowcount

    return {
        "removed": deleted > 0,
        "deleted_count": deleted,
        "mudra_name": clean_name,
        "practiced_date": today_str,
    }


@router.get("/reports/my")
def get_my_report(
    date_filter: Literal["all", "today", "7days", "past"] = Query(default="all"),
    user: dict = Depends(get_current_user),
):
    return build_student_report(user["id"], date_filter=date_filter)


@router.get("/reports/my/csv")
def export_my_report_csv(user: dict = Depends(get_current_user)):
    report = build_student_report(user["id"], date_filter="all")
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Student Name", "Username", "Date", "Time", "Mudra", "Group", "Mode", "Accuracy (%)"])

    for group_item in report["history_by_date"]:
        for entry in group_item["entries"]:
            time_part = entry["practiced_at"].split("T")[-1]
            writer.writerow([
                user["full_name"],
                user["username"],
                entry["practiced_date"],
                time_part,
                entry["mudra_name"],
                entry["mudra_group"],
                entry["mode"],
                entry["accuracy"],
            ])

    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="mudratalk_report_{date.today().isoformat()}.csv"'},
    )


# --------------------------------------------------
# ADMIN ROUTES (TEACHERS + SUPER ADMIN)
# --------------------------------------------------

@router.get("/admin/students")
def list_students_with_progress(_admin: dict = Depends(require_admin)):
    today_str = date.today().isoformat()
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT
                u.id,
                u.full_name,
                u.username,
                u.is_active,
                u.created_at,
                COUNT(DISTINCT mp.mudra_name) AS total_mudras,
                COUNT(DISTINCT CASE WHEN mp.practiced_date = ? THEN mp.mudra_name END) AS learned_today,
                COUNT(mp.id) AS total_sessions,
                ROUND(CAST(COALESCE(AVG(mp.accuracy), 0) AS numeric), 1) AS avg_accuracy,
                MAX(mp.practiced_date) AS last_practiced
            FROM users u
            LEFT JOIN mudra_progress mp ON mp.user_id = u.id
            WHERE u.role = 'student'
            GROUP BY u.id
            ORDER BY (MAX(mp.practiced_date) IS NULL) ASC, MAX(mp.practiced_date) DESC, u.created_at DESC
            """,
            (today_str,),
        ).fetchall()

    students = []
    for r in rows:
        item = dict(r)
        item["avg_accuracy"] = round(float(item.get("avg_accuracy") or 0), 1)
        students.append(item)
    return {"students": students}


@router.get("/admin/students/{student_id}/report")
def get_student_report_for_admin(
    student_id: int,
    date_filter: Literal["all", "today", "7days", "past"] = Query(default="all"),
    _admin: dict = Depends(require_admin),
):
    return build_student_report(student_id, date_filter=date_filter)


# --------------------------------------------------
# SUPER ADMIN ROUTES (ONLY ROLE THAT CAN CREATE USERS)
# --------------------------------------------------

@router.get("/super-admin/overview")
def get_super_admin_overview(_super: dict = Depends(require_super_admin)):
    today_str = date.today().isoformat()
    with get_db() as conn:
        counts = conn.execute(
            """
            SELECT
                SUM(CASE WHEN role = 'student' THEN 1 ELSE 0 END) AS total_students,
                SUM(CASE WHEN role = 'admin' THEN 1 ELSE 0 END) AS total_admins,
                SUM(CASE WHEN role = 'super_admin' THEN 1 ELSE 0 END) AS total_super_admins
            FROM users
            """
        ).fetchone()

        active_today = conn.execute(
            "SELECT COUNT(DISTINCT user_id) AS cnt FROM mudra_progress WHERE practiced_date = ?",
            (today_str,),
        ).fetchone()["cnt"]

        total_logs = conn.execute("SELECT COUNT(*) AS cnt FROM mudra_progress").fetchone()["cnt"]

        top_mudras = conn.execute(
            """
            SELECT mudra_name, COUNT(*) AS practices, ROUND(CAST(AVG(accuracy) AS numeric), 1) AS avg_accuracy
            FROM mudra_progress
            GROUP BY mudra_name
            ORDER BY practices DESC
            LIMIT 8
            """
        ).fetchall()

    formatted_top_mudras = []
    for r in top_mudras:
        item = dict(r)
        item["avg_accuracy"] = round(float(item.get("avg_accuracy") or 0), 1)
        formatted_top_mudras.append(item)

    return {
        "total_students": counts["total_students"] or 0,
        "total_admins": counts["total_admins"] or 0,
        "total_super_admins": counts["total_super_admins"] or 0,
        "active_today": active_today or 0,
        "total_practice_logs": total_logs or 0,
        "top_mudras": formatted_top_mudras,
    }


@router.get("/super-admin/users")
def list_all_users(_super: dict = Depends(require_super_admin)):
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM users ORDER BY role DESC, created_at DESC").fetchall()
    return {"users": [_sanitize_user(r) for r in rows]}


@router.post("/super-admin/users", status_code=201)
def create_user_by_super_admin(
    body: CreateUserBySuperAdminRequest,
    _super: dict = Depends(require_super_admin),
):
    username = body.username.strip().lstrip("@").lower()
    if not username or " " in username:
        raise HTTPException(status_code=400, detail="Username cannot be empty or contain spaces.")

    now = datetime.now().isoformat(timespec="seconds")
    with get_db() as conn:
        if conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone():
            raise HTTPException(status_code=409, detail="Username already exists.")

        new_user_id = conn.insert_returning_id(
            """
            INSERT INTO users (full_name, username, password_hash, role, is_active, created_at)
            VALUES (?, ?, ?, ?, 1, ?)
            """,
            (body.full_name.strip(), username, hash_password(body.password), body.role, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM users WHERE id = ?", (new_user_id,)).fetchone()

    return {"user": _sanitize_user(row)}


@router.patch("/super-admin/users/{user_id}")
def update_user_by_super_admin(
    user_id: int,
    body: UpdateUserBySuperAdminRequest,
    current_super: dict = Depends(require_super_admin),
):
    if user_id == current_super["id"]:
        if body.is_active is False or (body.role and body.role != "super_admin"):
            raise HTTPException(
                status_code=400,
                detail="You cannot disable or demote your own Super Admin account.",
            )

    with get_db() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found.")

        new_role = body.role if body.role is not None else row["role"]
        new_active = int(body.is_active) if body.is_active is not None else row["is_active"]
        new_hash = hash_password(body.password) if body.password else row["password_hash"]

        conn.execute(
            "UPDATE users SET role = ?, is_active = ?, password_hash = ? WHERE id = ?",
            (new_role, new_active, new_hash, user_id),
        )
        conn.commit()
        updated = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()

    return {"user": _sanitize_user(updated)}


# --------------------------------------------------
# MULTI-LANGUAGE TEXT-TO-SPEECH PROXY + CACHE
# --------------------------------------------------

_TTS_CACHE: dict[tuple[str, str], bytes] = {}

_EDGE_TTS_VOICES = {
    "en": "en-IN-NeerjaNeural",
    "kn": "kn-IN-SapnaNeural",
    "hi": "hi-IN-SwaraNeural",
    "ta": "ta-IN-PallaviNeural",
    "te": "te-IN-ShrutiNeural",
    "ml": "ml-IN-SobhanaNeural",
}


def _split_tts_chunks(text: str, max_len: int = 180) -> list[str]:
    chunks: list[str] = []
    remaining = " ".join(text.split())
    while len(remaining) > max_len:
        window = remaining[:max_len]
        split_at = -1
        for sep in (". ", "। ", "! ", "? ", "; ", ", ", " "):
            idx = window.rfind(sep)
            if idx > max_len // 3:
                split_at = idx + len(sep)
                break
        if split_at <= 0:
            split_at = max_len
        chunk = remaining[:split_at].strip()
        if chunk:
            chunks.append(chunk)
        remaining = remaining[split_at:].strip()
    if remaining:
        chunks.append(remaining)
    return chunks


async def _synthesize_neural_tts(lang: str, clean_text: str) -> bytes:
    if edge_tts is None:
        raise RuntimeError("edge-tts package is not installed")
    voice = _EDGE_TTS_VOICES.get(lang, "en-IN-NeerjaNeural")
    communicator = edge_tts.Communicate(clean_text, voice, rate="-16%")
    parts: list[bytes] = []
    async for chunk in communicator.stream():
        if chunk.get("type") == "audio" and chunk.get("data"):
            parts.append(chunk["data"])
    audio = b"".join(parts)
    if not audio:
        raise RuntimeError("No neural audio returned")
    return audio


def _synthesize_legacy_tts(lang: str, clean_text: str) -> bytes:
    parts: list[bytes] = []
    for chunk in _split_tts_chunks(clean_text, max_len=180):
        resp = requests.get(
            "https://translate.googleapis.com/translate_tts",
            params={"ie": "UTF-8", "client": "gtx", "tl": lang, "q": chunk},
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=8,
        )
        if resp.status_code != 200 or not resp.content:
            raise HTTPException(status_code=502, detail="Could not generate speech audio.")
        parts.append(resp.content)
    return b"".join(parts)


@router.get("/tts")
async def synthesize_speech(
    lang: Literal["en", "hi", "te", "ta", "kn", "ml"] = Query(...),
    text: str = Query(..., min_length=1, max_length=1200),
    _user: dict = Depends(get_current_user),
):
    clean_text = text.strip()
    if not clean_text:
        raise HTTPException(status_code=400, detail="Text cannot be empty.")

    cache_key = (lang, f"neural:{clean_text}")
    audio_bytes = _TTS_CACHE.get(cache_key)
    if audio_bytes is None:
        try:
            audio_bytes = await _synthesize_neural_tts(lang, clean_text)
        except Exception:
            try:
                audio_bytes = _synthesize_legacy_tts(lang, clean_text)
            except HTTPException:
                raise
            except Exception:
                raise HTTPException(status_code=502, detail="Text-to-speech service unavailable.")

        if len(_TTS_CACHE) >= 500:
            _TTS_CACHE.clear()
        _TTS_CACHE[cache_key] = audio_bytes

    return Response(
        content=audio_bytes,
        media_type="audio/mpeg",
        headers={"Cache-Control": "public, max-age=86400"},
    )

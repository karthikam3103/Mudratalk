# MUDRATALK Backend

FastAPI backend for **MUDRATALK**, serving authentication, student/admin progress tracking and reports, Edge-TTS voice synthesis, and optional server-side CNN / MediaPipe landmark model endpoints.

> **Note:** Live single-hand recognition in the web app currently runs **client-side** in the browser via [`frontend/src/landmarkClassifier.js`](../frontend/src/landmarkClassifier.js) (MediaPipe Hands 21 landmarks). The backend does not need manual webcam sample collection or retraining for normal single-hand recognition.

## Setup

Install dependencies from the project root:

```sh
python3 -m pip install -r backend/requirements.txt
```

Start FastAPI from the project root:

```sh
python3 -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

To skip loading the optional TensorFlow CNN model on startup:

```sh
ENABLE_CNN=false python3 -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

## Key Components

- **`backend/auth_reports.py`** — Authentication (`/api/auth/me`, login/signup), student progress logging (`/api/progress/log`, `/api/progress/today`), reporting (`/api/reports/my`, admin/super-admin routes), and speech synthesis (`/api/tts` via `edge-tts`). Uses PostgreSQL when `DATABASE_URL` is set, otherwise SQLite (`MUDRATALK_DB_PATH` or `backend/mudratalk.db`).
- **`backend/main.py`** — Main FastAPI app with CORS configuration, static serving of `frontend/dist` when built, and optional ML endpoints:
  - `GET /api/model/status` — Checks whether optional server-side models are loaded.
  - `POST /api/predict` — Runs combined predictions when `mudra_cnn.keras` and/or `mudra_model_landmarks.pkl` (+ `hand_landmarker.task`) are present.
  - `POST /api/collect` (admin only) — Saves labeled frames into `dataset/train/<Mudra name>/`.
  - `POST /api/train` (admin only) — Returns instructions to train offline via `backend/train_cnn.py` and restart the backend.

## Environment Variables

- `DATABASE_URL` — Optional PostgreSQL URL (`postgres://` or `postgresql://`).
- `MUDRATALK_DB_PATH` — Optional path to the local SQLite database file.
- `ENABLE_CNN` — Set to `false` (or `0`/`no`) to disable loading `backend/mudra_cnn.keras`.


from __future__ import annotations

import io
import json
import os
import pickle
import uuid
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision
from sklearn.neural_network import MLPClassifier

from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError

try:
    from .auth_reports import init_db, require_admin, router as auth_router
except ImportError:
    from auth_reports import init_db, require_admin, router as auth_router


# --------------------------------------------------
# 1. PATHS AND SETTINGS
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
FRONTEND_DIST_DIR = PROJECT_DIR / "frontend" / "dist"

DATASET_DIR = PROJECT_DIR / "dataset"
SAMPLE_DIR = DATASET_DIR / "train"

# CNN Model
MODEL_PATH = BASE_DIR / "mudra_cnn.keras"
CLASS_NAMES_PATH = BASE_DIR / "mudra_classes.json"

# Landmark Model
LANDMARK_MODEL_PATH = BASE_DIR / "mudra_model_landmarks.pkl"
LANDMARK_CLASSES_PATH = BASE_DIR / "mudra_landmarks_classes.json"
LANDMARK_TASK_MODEL = BASE_DIR / "hand_landmarker.task"

IMAGE_SIZE = (128, 128)
MAX_IMAGE_BYTES = 10 * 1024 * 1024
CONFIDENCE_THRESHOLD = 0.45
LANDMARK_CONFIDENCE_THRESHOLD = 0.55


# --------------------------------------------------
# 2. MUDRA LABELS ALLOWED FOR COLLECTION
# --------------------------------------------------

ALLOWED_MUDRAS = {
    "Pataka", "Tripataka", "Ardhapataka", "Kartarimukha 1",
    "Kartarimukha 2", "Mayura", "Ardhacandra", "Arala", "Sukatunda",
    "Musti", "Sikhara", "Kapittha", "Katakamukha 1", "Katakamukha 2",
    "Katakamukha 3", "Suci", "Candrakala", "Padmakosa", "Sarpasiras",
    "Mrgasirsa", "Simhamukha", "Kangula 1", "Kangula 2", "Alapadma",
    "Catura", "Bhramara", "Hamsasya", "Hamsapaksa", "Samdamsa", "Mukula",
    "Tamracuda", "Trisula 1", "Trisula 2", "Vyaghra / Urnanabha",
    "Ardhasuci", "Bana", "Palli", "Pralambha", "Trilinga", "Ardha Kangula",
    "Anjali", "Kapota", "Karkata", "Svastika", "Dolahasta", "Puspaputa",
    "Utsanga 1", "Utsanga 2", "Sivalinga", "Katakavardhana",
    "Kartarisvastika", "Sakata", "Sankha", "Cakra", "Samputa", "Pasa",
    "Kilaka", "Matsya", "Kurma", "Varaha", "Garuda", "Nagabandha",
    "Khatva", "Bherunda", "Avahittha",
}


# --------------------------------------------------
# 3. FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="MUDRATALK: CNN-Based Mudra Recognition System",
    description="MUDRATALK API for Indian traditional dance mudra recognition.",
    version="3.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_origin_regex=r"^https://.*",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------
# 4. LOAD CNN MODEL AND CLASS LABELS
# --------------------------------------------------

cnn_model = None
class_names = []

# Landmark Model
landmark_model = None
landmark_classes = []
landmarker = None


def load_cnn_model():
    global cnn_model, class_names

    if cnn_model is not None:
        return

    if os.getenv("ENABLE_CNN", "true").strip().lower() in ("0", "false", "no"):
        print("CNN loading skipped (ENABLE_CNN=false).")
        return

    if not MODEL_PATH.exists():
        raise RuntimeError(f"CNN model not found: {MODEL_PATH}")

    if not CLASS_NAMES_PATH.exists():
        raise RuntimeError(
            f"Class labels not found: {CLASS_NAMES_PATH}"
        )

    import tensorflow as tf
    cnn_model = tf.keras.models.load_model(MODEL_PATH)

    with open(CLASS_NAMES_PATH, "r", encoding="utf-8") as file:
        class_names = json.load(file)

    if len(class_names) != cnn_model.output_shape[-1]:
        raise RuntimeError(
            "Number of class labels does not match CNN output."
        )

    print("MUDRATALK CNN loaded successfully.")
    print(f"Number of classes: {len(class_names)}")


def load_landmark_model():
    global landmark_model, landmark_classes, landmarker

    if landmark_model is not None:
        return

    if not LANDMARK_MODEL_PATH.exists():
        raise RuntimeError(f"Landmark model not found: {LANDMARK_MODEL_PATH}")

    if not LANDMARK_CLASSES_PATH.exists():
        raise RuntimeError(
            f"Landmark class labels not found: {LANDMARK_CLASSES_PATH}"
        )

    if not LANDMARK_TASK_MODEL.exists():
        raise RuntimeError(f"MediaPipe task model not found: {LANDMARK_TASK_MODEL}")

    with open(LANDMARK_MODEL_PATH, "rb") as f:
        landmark_model = pickle.load(f)

    with open(LANDMARK_CLASSES_PATH, "r", encoding="utf-8") as f:
        landmark_classes = json.load(f)

    # Initialize MediaPipe HandLandmarker
    base_options = mp_python.BaseOptions(model_asset_path=str(LANDMARK_TASK_MODEL))
    options = vision.HandLandmarkerOptions(
        base_options=base_options,
        running_mode=vision.RunningMode.IMAGE,
        num_hands=1,
        min_hand_detection_confidence=0.5,
        min_hand_presence_confidence=0.5,
        min_tracking_confidence=0.5,
    )
    landmarker = vision.HandLandmarker.create_from_options(options)

    print("MUDRATALK Landmark model loaded successfully.")
    print(f"Number of classes: {len(landmark_classes)}")


@app.on_event("startup")
def startup_event():
    init_db()
    try:
        load_cnn_model()
    except Exception as error:
        print(f"CNN loading error: {error}")

    try:
        load_landmark_model()
    except Exception as error:
        print(f"Landmark loading error: {error}")


# --------------------------------------------------
# 5. IMAGE PROCESSING
# --------------------------------------------------

def decode_image(image_bytes: bytes) -> np.ndarray:
    try:
        source = io.BytesIO(image_bytes)
        Image.open(source).verify()

        source.seek(0)
        image = Image.open(source).convert("RGB")

    except (UnidentifiedImageError, OSError, ValueError):
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is not a valid image."
        )

    return cv2.cvtColor(
        np.asarray(image),
        cv2.COLOR_RGB2BGR
    )


async def read_image(file: UploadFile) -> np.ndarray:
    if file.content_type not in (
        "image/jpeg",
        "image/png",
        "image/webp",
    ):
        raise HTTPException(
            status_code=400,
            detail="Please upload a JPEG, PNG, or WebP image."
        )

    image_bytes = await file.read()

    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Image must be smaller than 10 MB."
        )

    return decode_image(image_bytes)


def extract_hand_crop(image: np.ndarray) -> tuple[np.ndarray, bool]:
    # Center-crop to the guide area to isolate the hand and exclude side borders
    h, w = image.shape[:2]
    min_dim = min(h, w)
    start_x = max(0, (w - min_dim) // 2)
    start_y = max(0, (h - min_dim) // 2)
    crop = image[start_y:start_y + min_dim, start_x:start_x + min_dim]
    return crop, True


def prepare_cnn_input(image: np.ndarray) -> np.ndarray:
    # Convert OpenCV BGR image to RGB.
    rgb_image = cv2.cvtColor(
        image,
        cv2.COLOR_BGR2RGB
    )

    # Resize to the CNN training image size.
    resized = cv2.resize(
        rgb_image,
        IMAGE_SIZE
    )

    # CNN expects a batch of images.
    batch = np.expand_dims(resized, axis=0)

    return batch.astype(np.float32)


# --------------------------------------------------
# LANDMARK EXTRACTION AND PREDICTION
# --------------------------------------------------

def normalize_landmarks(landmarks: np.ndarray) -> np.ndarray:
    """Normalize landmarks to be relative to the wrist and scale-invariant."""
    landmarks = landmarks.reshape(21, 3)
    wrist = landmarks[0]
    landmarks -= wrist
    max_dist = np.max(np.linalg.norm(landmarks, axis=1))
    if max_dist > 0:
        landmarks /= max_dist
    return landmarks.flatten()


def extract_landmarks(image: np.ndarray) -> np.ndarray | None:
    if landmarker is None:
        return None

    # Convert BGR to RGB
    image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=image_rgb)

    results = landmarker.detect(mp_image)

    if not results.hand_landmarks:
        return None

    hand_landmarks = results.hand_landmarks[0]
    feature_vector = np.array([[lm.x, lm.y, lm.z] for lm in hand_landmarks]).flatten()

    return normalize_landmarks(feature_vector)


def predict_landmarks(image: np.ndarray) -> dict:
    """Run landmark-based prediction on the image."""
    if landmark_model is None or landmarker is None:
        return {
            "model": "MUDRATALK Landmarks",
            "recognized": False,
            "prediction": None,
            "candidate": None,
            "accuracy": 0.0,
            "message": "Landmark model not loaded."
        }

    features = extract_landmarks(image)
    if features is None:
        return {
            "model": "MUDRATALK Landmarks",
            "recognized": False,
            "prediction": None,
            "candidate": None,
            "accuracy": 0.0,
            "message": "No hand landmarks detected."
        }

    probabilities = landmark_model.predict_proba([features])[0]
    index = int(np.argmax(probabilities))
    score = float(probabilities[index])
    recognized = score >= LANDMARK_CONFIDENCE_THRESHOLD
    name = landmark_classes[index]

    return {
        "model": "MUDRATALK Landmarks",
        "recognized": recognized,
        "prediction": name if recognized else None,
        "candidate": name,
        "accuracy": score,
        "message": f"Detected {name}." if recognized else "Gesture unclear (landmarks)."
    }


# --------------------------------------------------
# 6. HOME ROUTE
# --------------------------------------------------

@app.get("/api/health")
def health():
    return {
        "project": "MUDRATALK",
        "status": "Backend running",
        "models": {
            "cnn": cnn_model is not None,
            "landmarks": landmark_model is not None,
        },
    }


@app.get("/")
def home():
    index_file = FRONTEND_DIST_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return health()


# --------------------------------------------------
# 7. MODEL STATUS
# --------------------------------------------------

@app.get("/api/model/status")
def model_status():
    cnn_ready = cnn_model is not None
    landmark_ready = landmark_model is not None

    counts = {}

    for mudra in class_names:
        folder = SAMPLE_DIR / mudra

        if folder.exists():
            counts[mudra] = sum(
                1
                for file in folder.glob("*")
                if file.suffix.lower() in {
                    ".jpg", ".jpeg", ".png"
                }
            )
        else:
            counts[mudra] = 0

    return {
        "cnn": {
            "ready": cnn_ready,
            "classes": class_names if cnn_ready else [],
            "counts": counts,
            "total": sum(counts.values()),
            "model": "MUDRATALK CNN",
        },
        "landmarks": {
            "ready": landmark_ready,
            "classes": landmark_classes if landmark_ready else [],
            "model": "MUDRATALK Landmarks",
        },
    }


# --------------------------------------------------
# 8. COLLECT TRAINING SAMPLE
# --------------------------------------------------

@app.post("/api/collect")
async def collect_sample(
    file: UploadFile = File(...),
    mudra: str = Query(...),
    _admin: dict = Depends(require_admin),
):
    if mudra not in ALLOWED_MUDRAS:
        raise HTTPException(
            status_code=400,
            detail="Choose a valid mudra label."
        )

    image = await read_image(file)

    target = SAMPLE_DIR / mudra
    target.mkdir(parents=True, exist_ok=True)

    filename = target / f"{uuid.uuid4().hex}.jpg"

    if not cv2.imwrite(str(filename), image):
        raise HTTPException(
            status_code=500,
            detail="Could not save this training sample."
        )

    count = sum(1 for f in target.glob("*.jpg"))

    return {
        "saved": True,
        "mudra": mudra,
        "count": count,
    }


# --------------------------------------------------
# 9. TRAINING ROUTE
# --------------------------------------------------

@app.post("/api/train")
def train_model(_admin: dict = Depends(require_admin)):
    raise HTTPException(
        status_code=409,
        detail=(
            "CNN training is performed using "
            "backend/train_cnn.py. Run that script "
            "and restart the backend to load the new model."
        )
    )


# --------------------------------------------------
# 10. COMBINED PREDICTION (CNN + Landmarks)
# --------------------------------------------------

def combine_predictions(cnn_result: dict, landmark_result: dict) -> dict:
    """
    Combine CNN and Landmark predictions using weighted confidence.
    If both agree, boost confidence. If they disagree, prefer the higher confidence one.
    """
    cnn_rec = cnn_result.get("recognized", False)
    lm_rec = landmark_result.get("recognized", False)
    cnn_name = cnn_result.get("candidate")
    lm_name = landmark_result.get("candidate")
    cnn_conf = cnn_result.get("accuracy", 0.0)
    lm_conf = landmark_result.get("accuracy", 0.0)

    # If both agree and are recognized
    if cnn_rec and lm_rec and cnn_name == lm_name:
        combined_conf = min(0.99, (cnn_conf + lm_conf) / 2 + 0.15)  # Boost
        return {
            "recognized": True,
            "prediction": cnn_name,
            "candidate": cnn_name,
            "accuracy": combined_conf,
            "message": f"Strong match: {cnn_name}",
            "agreement": "both",
            "cnn_confidence": cnn_conf,
            "landmark_confidence": lm_conf,
        }

    # If both agree but neither is above threshold
    if not cnn_rec and not lm_rec and cnn_name == lm_name:
        combined_conf = max(cnn_conf, lm_conf)
        return {
            "recognized": False,
            "prediction": None,
            "candidate": cnn_name,
            "accuracy": combined_conf,
            "message": f"Both models suggest {cnn_name} but confidence is low.",
            "agreement": "both_low",
            "cnn_confidence": cnn_conf,
            "landmark_confidence": lm_conf,
        }

    # Disagreement or only one recognized - pick higher confidence
    if cnn_conf >= lm_conf:
        primary = cnn_result
        primary["model"] = "MUDRATALK CNN (primary)"
    else:
        primary = landmark_result
        primary["model"] = "MUDRATALK Landmarks (primary)"

    primary["agreement"] = "disagree" if cnn_name != lm_name else "single"
    primary["cnn_confidence"] = cnn_conf
    primary["landmark_confidence"] = lm_conf

    return primary


@app.post("/api/predict")
async def predict_mudra(file: UploadFile = File(...)):

    image = await read_image(file)

    # Run CNN prediction
    cnn_result = {
        "recognized": False,
        "prediction": None,
        "candidate": None,
        "accuracy": 0.0,
        "message": "CNN model not loaded.",
        "model": "MUDRATALK CNN",
    }

    if cnn_model is not None:
        hand_crop, hand_detected = extract_hand_crop(image)
        if hand_detected:
            model_input = prepare_cnn_input(hand_crop)
            probabilities = cnn_model.predict(model_input, verbose=0)[0]
            index = int(np.argmax(probabilities))
            score = float(probabilities[index])
            recognized = score >= CONFIDENCE_THRESHOLD
            name = class_names[index]
            cnn_result = {
                "status": "prediction",
                "recognized": recognized,
                "prediction": name if recognized else None,
                "candidate": name,
                "accuracy": score,
                "message": f"Detected {name}." if recognized else "Gesture unclear (CNN).",
                "model": "MUDRATALK CNN",
            }
        else:
            cnn_result["message"] = "No hand crop detected (CNN)."

    # Run Landmark prediction
    landmark_result = predict_landmarks(image)

    # Combine results
    combined = combine_predictions(cnn_result, landmark_result)

    return {
        "status": "prediction",
        "combined": combined,
        "cnn": cnn_result,
        "landmarks": landmark_result,
    }


app.include_router(auth_router)

if FRONTEND_DIST_DIR.exists():
    app.mount(
        "/",
        StaticFiles(directory=FRONTEND_DIST_DIR, html=True),
        name="frontend",
    )

"""Train and cache a MediaPipe landmark mudra image classifier using the new Tasks API."""

from __future__ import annotations

import json
import pickle
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision
from sklearn.neural_network import MLPClassifier

# --- Configuration ---
ROOT = Path(__file__).resolve().parent.parent
DATASET_DIR = ROOT / "dataset"
MODEL_PATH = Path(__file__).resolve().parent / "mudra_model_landmarks.pkl"
CLASS_NAMES_PATH = Path(__file__).resolve().parent / "mudra_landmarks_classes.json"
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}
MODEL_ASSET_PATH = Path(__file__).resolve().parent / "hand_landmarker.task"

# --- Initialize MediaPipe HandLandmarker (New Tasks API) ---
def get_landmarker():
    if not MODEL_ASSET_PATH.exists():
        raise FileNotFoundError(
            f"MediaPipe model not found at {MODEL_ASSET_PATH}. "
            "Please ensure 'hand_landmarker.task' is in the backend folder."
        )

    base_options = mp_python.BaseOptions(model_asset_path=str(MODEL_ASSET_PATH))
    options = vision.HandLandmarkerOptions(
        base_options=base_options,
        running_mode=vision.RunningMode.IMAGE,
        num_hands=1,
        min_hand_detection_confidence=0.5,
        min_hand_presence_confidence=0.5,
        min_tracking_confidence=0.5,
    )
    return vision.HandLandmarker.create_from_options(options)

try:
    landmarker = get_landmarker()
except Exception as e:
    print(f"MediaPipe initialization failed: {e}")
    landmarker = None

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

    # Convert BGR (OpenCV) to RGB
    image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

    # Create MediaPipe Image object
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=image_rgb)

    # Detect landmarks
    results = landmarker.detect(mp_image)

    if not results.hand_landmarks:
        return None

    # Extract first hand's landmarks
    hand_landmarks = results.hand_landmarks[0]
    feature_vector = np.array([[lm.x, lm.y, lm.z] for lm in hand_landmarks]).flatten()

    return normalize_landmarks(feature_vector)

def train_landmark_classifier():
    if landmarker is None:
        raise RuntimeError("MediaPipe HandLandmarker could not be initialized.")

    features, labels = [], []
    counts = {}

    train_path = DATASET_DIR / "train"
    if not train_path.exists():
        raise ValueError(f"Training path not found at {train_path}")

    label_dirs = sorted([d for d in train_path.iterdir() if d.is_dir()])
    print(f"Found {len(label_dirs)} mudra classes.")

    for i, label_dir in enumerate(label_dirs):
        images = [p for p in label_dir.iterdir() if p.suffix.lower() in IMAGE_EXTENSIONS]
        if not images:
            continue

        print(f"[{i+1}/{len(label_dirs)}] Processing {label_dir.name} ({len(images)} images)...", end="\r")
        counts[label_dir.name] = 0

        for image_path in images:
            image = cv2.imread(str(image_path))
            if image is not None:
                landmark_features = extract_landmarks(image)
                if landmark_features is not None:
                    features.append(landmark_features)
                    labels.append(label_dir.name)
                    counts[label_dir.name] += 1

    print("\nExtraction complete.")

    active_classes = list(set(labels))
    print(f"Hands detected in {len(active_classes)} out of {len(label_dirs)} classes.")

    if len(features) < 10:
        raise ValueError(f"Too few hands detected ({len(features)} total). Add more clear images to the dataset.")

    print("Training neural network model...")
    model = MLPClassifier(
        hidden_layer_sizes=(256, 128, 64),
        max_iter=1000,
        activation='relu',
        solver='adam',
        random_state=42,
        verbose=False
    )
    model.fit(np.asarray(features), np.asarray(labels))

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    with MODEL_PATH.open("wb") as model_file:
        pickle.dump(model, model_file)

    with open(CLASS_NAMES_PATH, "w") as f:
        json.dump(model.classes_.tolist(), f)

    return {
        "classes": model.classes_.tolist(),
        "total_samples": len(labels),
        "class_counts": counts,
        "saved_to": str(MODEL_PATH)
    }

if __name__ == "__main__":
    print("Starting full MediaPipe Landmark training (Tasks API)...")
    try:
        results = train_landmark_classifier()
        print("\nTraining complete!")
        print(f"Total samples trained: {results['total_samples']}")
        print(f"Model saved to: {results['saved_to']}")
        print(f"Classes synchronized to: {CLASS_NAMES_PATH}")
    except Exception as e:
        print(f"\nTraining failed: {e}")
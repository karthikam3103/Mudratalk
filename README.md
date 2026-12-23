# MUDRATALK

**MUDRATALK** is a web application for learning, exploring, and recognizing classical Bharatanatyam hand mudras (*Hastas*). It combines a React + Vite frontend with real-time browser-based MediaPipe 21-landmark recognition, a multilingual Mudra Library with audio narration, and a FastAPI backend for authentication, progress tracking, reports, and speech synthesis.

## Features

- **Real-time single-hand recognition (in browser):** Uses **MediaPipe Hands** (21 hand landmarks) and the aspect-corrected geometric classifier in [`frontend/src/landmarkClassifier.js`](frontend/src/landmarkClassifier.js) directly in the browser.
  - Scale-, distance-, angle-, and background-invariant matching for **28 Asamyuta (single-hand) mudras**.
  - **Alapadma** uses strict aspect-corrected fan-arc and thumb-posture checks aligned with the library reference photo so casual flat splayed open hands are rejected as **`Unknown Pose`**.
  - Double-hand (*Samyuta Hasta*) live camera recognition is currently marked **Under Development**.
  - Includes live reference photo comparison and quick manual mudra selection.
- **Learn & Meanings:** Step-by-step mudra guide (with demonstration videos for Pataka, Tripataka, and Shivalinga) and cultural meanings in **6 languages** — English, Hindi, Telugu, Tamil, Kannada, and Malayalam.
- **Multilingual Mudra Library:** Searchable library with Single Hand (*Asamyuta Hasta*) and Double Hand (*Samyuta Hasta*) tabs, classical reference photos, and voice playback.
- **Portals & Progress Tracking:** Login system with Student progress/reports, Admin, and Super Admin panels backed by SQLite (local) or PostgreSQL (production via `DATABASE_URL`).

## Tech Stack

- **Frontend:** React 19, Vite 8, MediaPipe Hands (`@mediapipe/hands` loaded in `frontend/index.html`)
- **Backend:** FastAPI, Uvicorn, Edge-TTS, SQLite / PostgreSQL (`psycopg`), optional TensorFlow CNN & MediaPipe task landmark models

## Project Structure

```text
Mudratalk/
├── frontend/
│   ├── index.html                  # Loads MediaPipe Hands & app metadata
│   ├── public/
│   │   ├── mudras/                 # Reference mudra photos
│   │   ├── mudratalk-logo.jpg
│   │   ├── mudratalk_clean_dance_video.mp4
│   │   ├── pataka-demonstration.mp4
│   │   ├── tripataka-demonstration.mp4
│   │   └── shivalinga-demonstration.mp4
│   └── src/
│       ├── App.jsx                 # Main UI, Learn, Library, Camera & portals
│       ├── landmarkClassifier.js   # Strict client-side 21-landmark classifier
│       ├── AuthAndReports.jsx      # Login, Student, Admin, Super Admin views
│       ├── mudras.json             # Reference photo mappings
│       ├── mudraDetails.json       # Multilingual descriptions & uses
│       └── mudraTranslations.json  # Library translations (6 languages)
└── backend/
    ├── main.py                     # FastAPI app, optional CNN/landmark routes
    ├── auth_reports.py             # Auth, progress logs, reports & TTS API
    └── requirements.txt
```

## Run Locally

### 1. Start the frontend

```sh
cd frontend
npm install
npm run dev
```

Open the local Vite URL printed in the terminal (default `http://localhost:5173`). Grant camera permission when prompted in the Recognition section.

### 2. Start the backend

From the project root:

```sh
python3 -m pip install -r backend/requirements.txt
python3 -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

In development, the frontend automatically connects to `http://127.0.0.1:8000` (and in production builds to `https://mudratalk.onrender.com`), unless overridden with `VITE_API_URL`.

If you want to run the backend without loading the optional TensorFlow CNN model:

```sh
ENABLE_CNN=false python3 -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

## Environment Variables

| Variable | Location | Description |
| --- | --- | --- |
| `VITE_API_URL` | Frontend | Overrides the FastAPI backend base URL. |
| `DATABASE_URL` | Backend | Optional PostgreSQL connection string; falls back to SQLite when unset. |
| `MUDRATALK_DB_PATH` | Backend | Custom SQLite database file path (defaults to `backend/mudratalk.db`). |
| `ENABLE_CNN` | Backend | Set to `false` to skip loading `backend/mudra_cnn.keras` on startup. |

## Recognition Notes

- Live camera recognition in the UI runs **client-side** using `frontend/src/landmarkClassifier.js` — no backend training loop is required to test single-hand mudras.
- The backend still includes optional `/api/predict`, `/api/model/status`, and admin-protected `/api/collect` / `/api/train` endpoints for offline model experiments. See [`backend/README.md`](backend/README.md) for backend details.
- For accurate recognition, align your hand with the reference photo in the **Mudra Library**; casual or non-classical hand shapes are intentionally rejected as **`Unknown Pose`**.

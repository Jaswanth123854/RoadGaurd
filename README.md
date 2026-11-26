# RoadGuard AI

**AI-Powered Highway Road Damage Detection, Mapping, Condition Scoring & Maintenance Platform**

> **Capstone Project Title:** Intelligent Highway Road Damage Detection and Severity Assessment Using Deep Learning

RoadGuard AI is a full-stack computer vision and infrastructure intelligence platform built with **React**, **FastAPI**, **Ultralytics YOLOv8**, **PyTorch**, **OpenCV**, **Leaflet**, **SQLite/SQLAlchemy**, **Recharts**, and **ReportLab**.

---

## Core & Advanced Features

### Core Inspection Pipeline
- **Road Damage Detection (`D00`, `D10`, `D20`, `D40`)**: Single and batch image upload (JPG/JPEG/PNG/WEBP), bounding-box localization, confidence scoring, and honest **`TRAINED_MODEL`** vs **`DEMO_MODE`** reporting.
- **Explainable Severity Assessment (`0–100`)**: Region & overall severity (`LOW`, `MEDIUM`, `HIGH`) with transparent factor weights and dynamic maintenance recommendations.
- **Persistent SQLite History & Analytics**: Search, filter, sort, and explore live Recharts analytics.

### Advanced Platform Capabilities
1. **GPS-Based Road Damage Mapping (Leaflet + OpenStreetMap)**: Optional manual or browser-permitted geolocation, severity-coded interactive markers, damage/date filtering, and click-to-inspect image popups (coordinates are never fabricated).
2. **Explainable AI (XAI) Visualizations**: Side-by-side comparison of Original, Annotated, and Saliency Explanation views plus per-detection geometric & confidence rationales—honestly distinguishing heuristic/region saliency overlays from Grad-CAM.
3. **Video-Based Road Inspection**: Streaming OpenCV frame extraction (`MP4`, `AVI`, `MOV`, `MKV`, `WEBM`) with configurable sampling intervals (`0.25s–30s`), per-frame detection summaries, annotated video playback, and Video PDF reports.
4. **Estimated AI-Based Road Condition Index (`0–100`)**: Configurable index where `100` = optimal/undamaged and `0` = severe deterioration, clearly labeled as an AI surface estimate.
5. **Intelligent & Traffic-Aware Repair Priority Ranking**: Ranks inspections & segments (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`) with configurable weights and optional manual AADT/road importance inputs.
6. **Road Segment Progress Tracking**: Group inspections under named road segments, compare previous vs. latest condition/severity trends, and track before/after repairs.
7. **Maintenance Workflow**: Full work-order lifecycle (`Pending` → `In Progress` → `Completed`), personnel assignment, target dates, and post-repair photo uploads.
8. **Database-Grounded AI Inspection Assistant**: Answers analytical questions directly from SQLite via secure structured queries (zero arbitrary SQL, zero external API keys required).
9. **Mobile Inspection Mode**: Responsive navigation, touch-friendly controls, and mobile rear-camera capture (`capture="environment"`).
10. **Advanced PDF Reports (ReportLab)**: Individual inspection reports (with GPS, Condition Index, Priority, and XAI image), Video inspection PDFs, Road Segment progress PDFs, and Network Summary PDFs.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, Vite, Tailwind CSS, React Router, Leaflet, Recharts, Lucide React, Axios |
| **Backend** | Python 3.10+, FastAPI, Uvicorn, Pydantic v2 |
| **Deep Learning & CV** | Ultralytics YOLOv8, PyTorch, Torchvision, OpenCV, Pillow, NumPy |
| **Database & Analytics** | SQLite (with safe schema migrations), SQLAlchemy 2.0, Pandas |
| **PDF & Testing** | ReportLab, Pytest, FastAPI TestClient (`httpx`) |

---

## Local Setup & Running

### 1. Backend
```powershell
cd "RoadGuard-AI\backend"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
- Swagger UI: `http://localhost:8000/docs`
- Health Check: `http://localhost:8000/api/health`

### 2. Frontend
```powershell
cd "RoadGuard-AI\frontend"
npm install
npm run dev
```
- Web App: `http://localhost:5173`
- Ready-to-upload test images are provided in `RoadGuard-AI\sample_images\`.

### 3. Automated Tests
```powershell
cd "RoadGuard-AI\backend"
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Extended API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Backend, DB, and YOLO/DEMO mode status |
| `POST` | `/api/detect` & `/api/detect/batch` | Single/batch image detection (optional GPS & segment) |
| `PATCH` | `/api/inspections/{id}` | Attach or edit GPS coordinates, segment, or maintenance status |
| `GET` | `/api/map` | Filterable GPS map markers |
| `GET/POST/PATCH/DELETE` | `/api/segments` | Road segment & manual traffic management + progression |
| `GET` | `/api/priority` | Configurable traffic-aware repair priority ranking |
| `GET/POST/PATCH/DELETE` | `/api/tasks` | Maintenance work-order management & after-repair photo upload |
| `POST/GET/DELETE` | `/api/videos/detect` & `/api/videos` | Streaming video inspection & frame extraction |
| `POST` | `/api/assistant/query` | Structured database-grounded AI Inspection Assistant |
| `GET` | `/api/report/{id}`, `/api/report/video/{id}`, `/api/report/segment/{id}`, `/api/report/summary` | ReportLab PDF exports |

---

## Training & Deployment

- **Dataset & YOLO Training**: See [`training/README.md`](training/README.md) for RDD2022 preparation, Colab/local GPU training, and genuine test evaluation.
- **Architecture Diagrams**: See [`docs/architecture.md`](docs/architecture.md).
- **Deployment**: Configured for **Vercel** (`frontend/vercel.json`) and **Render/Railway** (`backend/render.yaml`, `backend/Procfile`) with persistent disk guidance for SQLite and media storage.

---

## Limitations & Disclaimer

- Severity scores, Estimated AI-Based Road Condition Scores, priority rankings, and maintenance recommendations are preliminary visual estimates and must be validated by qualified highway maintenance engineers before field work.
- Traffic volumes (AADT) and GPS coordinates are stored strictly when provided by the user or device permission and are never fabricated.

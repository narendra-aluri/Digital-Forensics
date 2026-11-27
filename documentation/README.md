# ForensicAI Platform — Complete Project Guide

> **Explainable AI-Based Social Media and Messaging Application Forensics**  
> BTech Final-Year Major Project | Computer Science & Engineering

---

## Table of Contents

1. [Project Introduction](#1-project-introduction)
2. [Project Architecture](#2-project-architecture)
3. [Technology Stack](#3-technology-stack)
4. [Folder Structure](#4-folder-structure)
5. [Prerequisites](#5-prerequisites)
6. [Backend Setup](#6-backend-setup)
7. [Frontend Setup](#7-frontend-setup)
8. [Database Initialization](#8-database-initialization)
9. [ML Model Training](#9-ml-model-training)
10. [Running the Application](#10-running-the-application)
11. [Demo Investigation](#11-demo-investigation)
12. [API Reference Summary](#12-api-reference-summary)
13. [Troubleshooting](#13-troubleshooting)
14. [Current Limitations & Ethics](#14-current-limitations--ethics)

---

## 1. Project Introduction

### Title
**Explainable AI-Based Social Media and Messaging Application Forensics**

### Objective
Build a full-stack digital forensics platform that enables investigators to:
- Ingest and preserve digital evidence from mobile devices and social-media app databases
- Automatically recover deleted or fragmented artefacts using file-carving techniques
- Extract structured artefacts (messages, contacts, media metadata) from application databases
- Classify recovered files into forensic categories using an explainable AI (XAI) model
- Visualise entity relationships through an interactive correlation graph
- Construct a chronological event timeline for each investigation
- Generate court-ready PDF forensic reports with chain-of-custody hashes

### What It Does
| Feature | Description |
|---------|-------------|
| Evidence Management | Upload evidence ZIP/images; SHA-256 integrity verification; audit log |
| File Recovery | SQLite table dump + file-signature carving from raw binary blobs |
| Artefact Extraction | WhatsApp `msgstore.db`, generic JSON, plain-text message extraction |
| AI Classification | Random-Forest classifier with LIME-style feature-importance explanations |
| Correlation Graph | Pure-Python graph engine; degree centrality; entity-link visualisation |
| Timeline | Chronological event viewer with category and date filters |
| PDF Reports | ReportLab-generated reports with hashes, stats, and artefact tables |
| Audit Trail | Every API action logged with timestamp, user, and action description |

---

## 2. Project Architecture

### ASCII Architecture Diagram

```
┌──────────────────────────────────────────────────────────────────────┐
│                        BROWSER (React + Vite)                        │
│   Dashboard | Investigations | Evidence | Recovery | Classification  │
│   Correlation Graph | Timeline | Reports | Explainability             │
└───────────────────────────────┬──────────────────────────────────────┘
                                │  REST / JSON  (port 5173 → 5000)
                                ▼
┌──────────────────────────────────────────────────────────────────────┐
│                      FLASK REST API  (port 5000)                     │
│                                                                      │
│  ┌─────────────┐ ┌──────────┐ ┌───────────┐ ┌───────────────────┐  │
│  │Investigations│ │ Evidence │ │ Recovery  │ │   Extraction      │  │
│  └─────────────┘ └──────────┘ └───────────┘ └───────────────────┘  │
│  ┌──────────────┐ ┌──────────┐ ┌──────────┐ ┌───────────────────┐  │
│  │Classification│ │Correlation│ │ Timeline │ │   Reports/PDF     │  │
│  └──────────────┘ └──────────┘ └──────────┘ └───────────────────┘  │
│  ┌────────────────────────────────────────────────────────────────┐  │
│  │          ML Layer  (scikit-learn + LIME explanations)          │  │
│  └────────────────────────────────────────────────────────────────┘  │
│  ┌────────────────────────────────────────────────────────────────┐  │
│  │                SQLAlchemy ORM → SQLite (forensics.db)          │  │
│  └────────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────────┘
                                │
         ┌──────────────────────┼──────────────────────┐
         ▼                      ▼                      ▼
   uploads/            processed/               recovered/
(raw evidence)      (working copies)         (carved files)
```

### Component Overview

| Component | Location | Responsibility |
|-----------|----------|----------------|
| React SPA | `frontend/src/` | UI, API calls, visualisations |
| Flask API | `backend/app/routes/` | REST endpoints, business logic |
| SQLAlchemy Models | `backend/app/models/` | ORM entities, to_dict() |
| ML Classifier | `backend/app/ml/` | Training, inference, explanations |
| Forensic Engine | `backend/app/forensic/` | File carving, artefact extraction |
| Correlation Engine | `backend/app/correlation/` | Graph build, centrality |
| Report Generator | `backend/app/reports/` | ReportLab PDF builder |
| Helpers / Utils | `backend/app/utils/` | Hashing, file utils, audit logging |

---

## 3. Technology Stack

| Category | Technology | Version | Purpose |
|----------|-----------|---------|---------|
| **Frontend Framework** | React | 18.x | Component-based UI |
| **Build Tool** | Vite | 5.x | Dev server, HMR, bundling |
| **UI Styling** | Tailwind CSS | 3.x | Utility-first responsive design |
| **HTTP Client** | Axios | 1.x | REST API communication |
| **Routing** | React Router DOM | 6.x | Client-side routing |
| **Data Visualisation** | Recharts | 2.x | Charts and graphs |
| **Graph Visualisation** | React Force Graph | 1.x | Correlation network graph |
| **Notifications** | React Hot Toast | 2.x | In-app toast notifications |
| **Backend Framework** | Flask | 3.x | REST API server |
| **ORM** | Flask-SQLAlchemy | 3.x | Database abstraction layer |
| **CORS** | Flask-CORS | 4.x | Cross-origin request handling |
| **ML Library** | scikit-learn | 1.4+ | Random Forest classifier |
| **Data Processing** | Pandas + NumPy | 2.x / 1.x | Dataset manipulation |
| **PDF Generation** | ReportLab | 4.x | Court-ready report output |
| **Env Config** | python-dotenv | 1.x | Environment variable loading |
| **Database** | SQLite 3 | bundled | Embedded forensic database |
| **Runtime — Backend** | Python | 3.9+ | Backend language |
| **Runtime — Frontend** | Node.js | 18+ | Frontend toolchain |

---

## 4. Folder Structure

```
DF/                                     ← Project root
├── README.md                           ← Quick-start guide (this file's parent)
├── start_project.bat                   ← One-click Windows launcher
├── .env.example                        ← Environment variable template
│
├── backend/
│   ├── config.py                       ← Flask configuration class
│   ├── run.py                          ← Application entry point
│   ├── requirements.txt                ← Python dependencies
│   ├── .gitignore
│   ├── venv/                           ← Virtual environment (not in git)
│   ├── database/
│   │   └── forensics.db                ← SQLite database (auto-created)
│   ├── uploads/                        ← Raw uploaded evidence
│   ├── processed/                      ← Working copies of evidence
│   ├── recovered/                      ← Carved/recovered artefacts
│   ├── models/                         ← Trained ML model files (.pkl)
│   ├── tests/                          ← Backend unit tests
│   └── app/
│       ├── __init__.py                 ← create_app(), blueprint registration
│       ├── models/
│       │   └── models.py               ← 13 SQLAlchemy ORM models
│       ├── routes/
│       │   ├── investigations.py       ← /api/investigations
│       │   ├── evidence.py             ← /api/evidence
│       │   ├── recovery.py             ← /api/recovery
│       │   ├── extraction.py           ← /api/extraction
│       │   ├── classification.py       ← /api/classification
│       │   ├── correlation.py          ← /api/correlation
│       │   ├── timeline.py             ← /api/timeline
│       │   ├── activity.py             ← /api/activity
│       │   ├── explainability.py       ← /api/explainability
│       │   ├── dashboard.py            ← /api/dashboard
│       │   ├── reports.py              ← /api/reports
│       │   └── audit.py                ← /api/audit
│       ├── ml/
│       │   └── classifier.py           ← ArtifactClassifier class
│       ├── forensic/                   ← File carving / extraction logic
│       ├── correlation/                ← Graph engine
│       ├── reports/                    ← PDF builder helpers
│       ├── services/                   ← Shared service layer
│       └── utils/
│           └── helpers.py              ← Hashing, audit, file utilities
│
├── frontend/
│   ├── package.json
│   ├── vite.config.js
│   ├── tailwind.config.js
│   ├── index.html
│   ├── public/
│   └── src/
│       ├── main.jsx                    ← React entry point
│       ├── App.jsx                     ← Router setup
│       ├── components/                 ← Reusable UI components
│       ├── pages/                      ← Route-level page components
│       ├── layouts/                    ← Layout wrappers
│       ├── services/                   ← API service modules (Axios)
│       ├── hooks/                      ← Custom React hooks
│       ├── assets/                     ← Static images / icons
│       └── styles/                     ← Global CSS / Tailwind extensions
│
├── datasets/
│   ├── synthetic/
│   │   └── generate_dataset.py         ← Dataset generator script
│   ├── training/
│   │   └── artifacts_training.csv      ← 80% training split (auto-generated)
│   └── testing/
│       └── artifacts_testing.csv       ← 20% testing split (auto-generated)
│
└── documentation/
    ├── README.md                       ← This file
    ├── SYSTEM_ARCHITECTURE.md
    ├── API_DOCUMENTATION.md
    ├── USER_GUIDE.md
    └── TESTING_REPORT.md
```

---

## 5. Prerequisites

| Requirement | Minimum Version | Check Command |
|-------------|----------------|---------------|
| Python | 3.9+ | `python --version` |
| pip | 22+ | `pip --version` |
| Node.js | 18+ | `node --version` |
| npm | 9+ | `npm --version` |
| Git | any | `git --version` |

> **Windows users:** Ensure Python and Node.js are on your system PATH.

---

## 6. Backend Setup

```bash
# 1. Navigate to backend directory
cd backend

# 2. Create virtual environment
python -m venv venv

# 3. Activate virtual environment
#    Windows:
venv\Scripts\activate
#    Linux/macOS:
source venv/bin/activate

# 4. Install dependencies
pip install -r requirements.txt

# 5. Copy environment file
copy ..\\.env.example .env        # Windows
cp ../.env.example .env           # Linux/macOS

# 6. Start development server
python run.py
```

The backend starts at **http://localhost:5000**.  
On first run, SQLite database and all required directories are created automatically.

---

## 7. Frontend Setup

```bash
# 1. Navigate to frontend directory
cd frontend

# 2. Install Node dependencies
npm install

# 3. Start development server
npm run dev
```

The frontend starts at **http://localhost:5173**.

---

## 8. Database Initialization

The database is initialized **automatically** on the first run of `python run.py`.  
Flask-SQLAlchemy's `db.create_all()` creates all 13 tables in `backend/database/forensics.db`.

No manual migration step is needed for development.

To reset the database:
```bash
del backend\database\forensics.db    # Windows
rm backend/database/forensics.db     # Linux/macOS
python run.py                        # Re-creates tables
```

---

## 9. ML Model Training

### Step 1 — Generate the synthetic dataset
```bash
python datasets/synthetic/generate_dataset.py
```
This writes `datasets/training/artifacts_training.csv` and `datasets/testing/artifacts_testing.csv`.

### Step 2 — Train the classifier
```bash
cd backend
python -c "from app.ml.classifier import ArtifactClassifier; c = ArtifactClassifier(); c.train('..\\datasets\\training\\artifacts_training.csv'); print('Model trained successfully')"
```
The trained model is saved to `backend/models/artifact_classifier.pkl`.

### Step 3 — Verify accuracy
```bash
python -c "
from app.ml.classifier import ArtifactClassifier
c = ArtifactClassifier()
c.load_model()
acc = c.evaluate('..\\datasets\\testing\\artifacts_testing.csv')
print(f'Test accuracy: {acc:.2%}')
"
```

---

## 10. Running the Application

### Option A — Automatic (Windows)
Double-click **`start_project.bat`** in the project root.  
This sets up venv, installs dependencies, and opens both backend and frontend in separate terminal windows.

### Option B — Manual (all platforms)

**Terminal 1 — Backend:**
```bash
cd backend
venv\Scripts\activate   # or source venv/bin/activate
python run.py
```

**Terminal 2 — Frontend:**
```bash
cd frontend
npm run dev
```

Open your browser at **http://localhost:5173**.

---

## 11. Demo Investigation

Follow these steps to run a complete demo investigation using the pre-loaded `DEMO-001` dataset.

### Step 1 — Create Investigation
1. Click **"New Investigation"** on the dashboard.
2. Set title: `DEMO-001 — WhatsApp Forensic Analysis`.
3. Set case number: `DEMO-001`.
4. Click **Create**.

### Step 2 — Upload Evidence
1. Navigate to the **Evidence** tab.
2. Click **"Upload Evidence"**.
3. Upload `sample_evidence.zip` (or any WhatsApp `msgstore.db`).
4. Wait for SHA-256 hash verification to complete (green ✓).

### Step 3 — Run File Recovery
1. Navigate to **Recovery**.
2. Click **"Start Recovery"**.
3. Wait for the job to finish; recovered artefacts appear in the results table.

### Step 4 — Extract Artefacts
1. Navigate to **Extraction**.
2. Click **"Start Extraction"**.
3. Messages, contacts, and media metadata are listed on completion.

### Step 5 — AI Classification
1. Navigate to **Classification**.
2. Click **"Classify Artefacts"**.
3. Each artefact receives a label and confidence score.
4. Click any row to view the **LIME explanation** (feature importance chart).

### Step 6 — Correlation Graph
1. Navigate to **Correlation**.
2. Click **"Build Graph"**.
3. Drag nodes to explore entity relationships.
4. High-degree nodes are highlighted automatically.

### Step 7 — Timeline
1. Navigate to **Timeline**.
2. Use date/category filters to narrow events.
3. Events are sorted chronologically.

### Step 8 — Generate Report
1. Navigate to **Reports**.
2. Click **"Generate PDF Report"**.
3. The PDF downloads automatically and includes hashes, artefact tables, and an AI summary.

---

## 12. API Reference Summary

> Full documentation: [`API_DOCUMENTATION.md`](API_DOCUMENTATION.md)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/dashboard/summary` | Global statistics |
| POST | `/api/investigations/` | Create investigation |
| GET | `/api/investigations/` | List all investigations |
| GET | `/api/investigations/<id>` | Get investigation details |
| PUT | `/api/investigations/<id>` | Update investigation |
| POST | `/api/evidence/upload` | Upload evidence file |
| GET | `/api/evidence/` | List all evidence |
| GET | `/api/evidence/<id>` | Get evidence details |
| POST | `/api/evidence/<id>/verify` | Verify SHA-256 integrity |
| POST | `/api/recovery/start` | Start file recovery job |
| GET | `/api/recovery/results` | Get recovery results |
| POST | `/api/extraction/start` | Start artefact extraction |
| GET | `/api/extraction/results` | Get extracted artefacts |
| POST | `/api/classification/start` | Run AI classification |
| GET | `/api/classification/results` | Get classification results |
| POST | `/api/correlation/start` | Build correlation graph |
| GET | `/api/correlation/results` | Get graph data |
| GET | `/api/timeline/` | Get timeline events |
| GET | `/api/activity/` | Get hourly/daily patterns |
| GET | `/api/explainability/<msg_id>` | Get XAI explanation |
| GET | `/api/reports/<inv_id>/pdf` | Download PDF report |
| GET | `/api/audit/` | Get audit log |

---

## 13. Troubleshooting

| Problem | Likely Cause | Fix |
|---------|-------------|-----|
| `ModuleNotFoundError` on startup | venv not activated | Run `venv\Scripts\activate` then `python run.py` |
| `pip install` fails | Old pip version | Run `python -m pip install --upgrade pip` first |
| Port 5000 already in use | Another service running | Change port in `run.py` → `app.run(port=5001)` |
| Port 5173 already in use | Another Vite server | Run `npm run dev -- --port 5174` |
| CORS error in browser | Backend not running | Ensure `python run.py` is running and check console for errors |
| `forensics.db` locked | Multiple Flask instances | Kill duplicate processes; only one backend instance should run |
| PDF not generating | ReportLab not installed | `pip install reportlab` |
| ML model not found | Model not trained yet | Follow [Section 9 — ML Model Training](#9-ml-model-training) |
| File upload fails (>500 MB) | MAX_CONTENT_LENGTH limit | Increase limit in `config.py` |
| Node modules missing | `npm install` not run | `cd frontend && npm install` |
| `venv` directory not found | Setup step skipped | `python -m venv venv` inside `backend/` |

---

## 14. Current Limitations & Ethics

### Current Limitations

| Area | Limitation |
|------|-----------|
| Authentication | No user login system; all data is globally accessible (demo only) |
| Scalability | SQLite is single-writer; not suitable for multi-user concurrent access |
| ML Accuracy | Classifier trained on synthetic data; real-world accuracy may vary |
| File Carving | Only supports SQLite table dump + basic signature carving (no full raw-disk carving) |
| Supported Apps | Extraction currently supports WhatsApp `msgstore.db` and generic JSON databases |
| Encryption | Encrypted WhatsApp backups (`.crypt12`/`.crypt14`) require a known decryption key |
| OS Support | `start_project.bat` is Windows-only; Linux/macOS users must start services manually |
| Report Format | PDF reports are static; no interactive export (JSON/HTML) yet |

### Ethical Disclaimer

> [!CAUTION]
> This platform is developed **strictly for academic and authorised law-enforcement research purposes**.
> - Do **not** use this tool on devices or data without **explicit written authorisation** from the data owner or relevant legal authority.
> - Processing personal communications data without consent may violate privacy laws (GDPR, IT Act 2000, CFAA, etc.).
> - The developers accept **no liability** for misuse of this software.
> - All test data used in this project is **synthetic** or publicly available; no real personal data has been used.

# CareBridge: AI-Assisted Pre-Consultation Patient History Digitization & OPD Management System

CareBridge is a pre-consultation healthcare workflow application designed for busy Indian hospital OPDs. It supports bilingual (English and Hindi) guided symptom collection, OCR digitization of prior prescriptions and laboratory reports, explainable rule-based red-flag triage alerts, clinician-reviewed summary drafts, and priority-aware OPD queue management.

> **Important Medical Safety Notice:** CareBridge is an **assistive pre-consultation tool only**. It does **not** independently diagnose patients, prescribe medications, recommend dosages, or replace clinical judgement. All triage alerts use transparent predefined demonstration rules, and all AI-generated clinical summaries remain editable drafts until verified by a doctor.

---

## Core Features Implemented

1. **Three Role-Based Dashboards**
   - **Patient Dashboard:** Registration with mandatory consent recording, bilingual UI (`EN` / `हिन्दी`), editable medical history, adaptive symptom questionnaire with Web Speech API voice input + manual fallback, PDF/JPG/PNG document upload with OCR extraction preview, chronological medical timeline, OPD queue token & estimated wait status, and draft clinical summary preview.
   - **Doctor Dashboard:** OPD consultation queue prioritized by triage severity, active explainable red-flag alerts with triggering symptoms and matched rule details, full patient clinical review workspace, editable OCR verification panel (`Needs Verification` vs `Verified`), editable & verifiable 8-section clinical summary, doctor notes, and previous visit history.
   - **Staff / Admin Dashboard:** Live OPD KPIs (registered patients, today's visits, waiting, in consultation, completed, active red-flag alerts), explainable alert acknowledgement, live queue status & room routing (`WAITING`, `PRIORITY_ESCALATED`, `IN_CONSULTATION`, `COMPLETED`), patient search, and interactive OPD analytics charts (with clearly labeled synthetic demonstration trend data).

2. **Backend & AI Modules (FastAPI + SQLAlchemy + SQLite)**
   - **Explainable AI Triage Engine** (`backend/app/services/triage_engine.py`): Configurable rule set in `triage_rules` generating `TriageAlert` records with exact triggering symptoms, reason, recommended staff action, and timestamps. Low-risk rules never override RED warnings or clinician decisions.
   - **Prescription & Lab Report OCR** (`backend/app/services/ocr_service.py`): Validates PDF/JPG/PNG uploads (up to 10 MB), extracts PDF text via `pypdf`, and extracts image text via `pytesseract` (when Tesseract is installed) or Windows built-in `Windows.Media.Ocr` fallback. Missing dosages or unreadable fields are explicitly flagged as `Needs Verification`.
   - **Clinical Summary Generator** (`backend/app/services/ai_summary_service.py`): Uses OpenAI-compatible API when `OPENAI_API_KEY` is configured, and falls back to a deterministic template summarizer when offline or without an API key.
   - **Smart Queue Service** (`backend/app/services/queue_service.py`): Sequential unique token generation (`CB-001`, `CB-002`, ...) with priority ordering and dynamic estimated wait calculation.
   - **Security & Auditing**: `bcrypt` password hashing, JWT authentication, role-based access control, restricted document download endpoint, consent tracking, and `audit_logs` table.

---

## Quick Start (Local Development)

### 1. Backend Setup (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python -m app.utils.seed
uvicorn app.main:app --reload --port 8000
```

- Swagger API Documentation: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/health`

### 2. Frontend Setup (React + Vite + TypeScript + Tailwind)

```powershell
cd frontend
npm install
npm run dev
```

- Application URL: `http://localhost:5173`

*(Note: On Windows PowerShell if `npm.ps1` is restricted by execution policy, run `npm.cmd install` and `npm.cmd run dev`.)*

---

## Demonstration Credentials (Synthetic Data Only)

| Role | Description | Email | Password |
| :--- | :--- | :--- | :--- |
| **Doctor** | Dr. Ananya Sharma (General Medicine OPD) | `doctor@carebridge.demo` | `Doctor@123` |
| **Staff / Admin** | Rajesh Kumar (OPD Coordinator) | `staff@carebridge.demo` | `Staff@123` |
| **Patient (Red Flag)** | Sunita Devi — Chest discomfort (3 days) + Shortness of breath (**RED Alert**) | `patient2@carebridge.demo` | `Patient@123` |
| **Patient (OCR & History)** | Ramesh Patel — Prior visit timeline + Sample PDF Lab Report & PNG Prescription | `patient3@carebridge.demo` | `Patient@123` |
| **Patient (Standard)** | Aarav Verma — Mild fever & cough (Waiting in queue) | `patient1@carebridge.demo` | `Patient@123` |
| **Patient (In Consultation)** | Meena Kumari — Hindi questionnaire entry | `patient4@carebridge.demo` | `Patient@123` |
| **Patient (Completed)** | Vikram Singh — Verified summary & completed visit | `patient5@carebridge.demo` | `Patient@123` |

---

## Environment Configuration (`.env.example`)

See `backend/.env.example` for optional `OPENAI_API_KEY`, `TESSERACT_CMD`, `AVG_CONSULTATION_MINUTES`, and `DATABASE_URL` (defaults to SQLite `carebridge.db`, schema is PostgreSQL-compatible via SQLAlchemy).

# CareBridge: AI-Assisted Pre-Consultation Patient History Digitization and Management System

> **"CareBridge — Bridging the gap between patients, doctors, and digital healthcare through intelligent pre-consultation history digitization and management."**

> **IMPORTANT CLINICAL & REGULATORY DISCLAIMER:**
> CareBridge is a pre-consultation history collection, digitization, and workflow-assistance prototype. It **must NOT** independently diagnose diseases, prescribe medicines, or replace qualified medical professionals. All rule-based clinical safety alerts and Clinical Decision Support (CDS) highlights remain strictly subject to review and approval by authorized medical staff. Do not deploy to live clinical settings without regulatory certification (HIPAA / India DPDP Act 2023 / DISHA / CDSCO / ABDM onboarding), HTTPS/TLS encryption, and encrypted database storage.

---

## System Architecture

```mermaid
flowchart TB
    subgraph L1["Layer 1: User Interface (React + Vite + Tailwind)"]
        UI1["Patient Kiosk (Voice / Touch / Text • 7 Languages • Accessibility)"]
        UI2["Doctor Dashboard (Summaries, CDS, Handover, Timeline, FHIR R4)"]
        UI3["Admin & Ops Dashboard (Queue, Analytics, Resources, Audit Chain)"]
        UI4["Offline-First Engine (IndexedDB Queue & Local Drafts)"]
    end

    subgraph L2["Layer 2: Application Backend (FastAPI REST APIs)"]
        API1["RBAC Auth & Session Revocation"]
        API2["Registration, Duplicate Detection & Consent"]
        API3["Smart OPD Queue, Appointments, Emergency & Feedback"]
    end

    subgraph L3["Layer 3: AI & Clinical Intelligence"]
        ENG1["Deterministic SOCRATES Dialogue State Machine"]
        ENG2["Explainable Rule-Based Red-Flag & Triage Engine"]
        ENG3["Clinical Decision Support & Smart Dept Suggestion"]
        ENG4["OCR Entity Extractor + Human Correction"]
        ENG5["Clinical & Doctor Handover Summary Generator"]
    end

    subgraph L4["Layer 4: Healthcare Data Management (SQLite / PostgreSQL)"]
        DB["Patients, Encounters, Consents, Documents, Queue, Appointments, Hash-Chained Audit Logs"]
    end

    subgraph L5["Layer 5: Interoperability"]
        INT1["HL7 FHIR R4 Bundle Generator & Validator"]
        INT2["ABHA / ABDM Mock & Sandbox-Ready Interface"]
    end

    L1 --> L2
    L2 --> L3
    L2 --> L4
    L3 --> L4
    L2 --> L5
```

---

## Implemented vs. Mocked vs. Future Features

| Capability | Status in Prototype | Notes |
|---|---|---|
| Patient Registration, Duplicate Detection, Caregiver Assist | **Implemented** | Masks mobile & ABHA numbers; never stores Aadhaar or OTPs |
| Multilingual Voice & Touch (EN, HI + MR/GU/TA/TE/BN prompts) | **Implemented** | Browser Web Speech API (`SpeechRecognition`) + TTS with adjustable speed |
| Accessibility Mode (Large Text, High Contrast, Visual/Sign Guide) | **Implemented** | Built into global header accessibility drawer |
| Deterministic Dialogue State Machine (SOCRATES + Full History) | **Implemented** | Rule-based transitions, validation, slot reuse, interruption recovery |
| Rule-Based Red-Flag & Explainable Triage Engine | **Implemented** | Non-diagnostic safety alerts with rule IDs & clinician explanations |
| Medical Document Upload + OCR Extraction & Correction | **Implemented (Hybrid)** | Extracts meds/dosages/labs/dates from `.txt`; `.pdf/.png/.jpg` use clearly labelled `placeholder_ocr` with editable human verification |
| Clinical Decision Support (CDS) & Smart Dept Assignment | **Implemented** | Missing fields, allergy-drug conflict checks, abnormal lab flags, advisory dept routing |
| Clinical Summary, Doctor Handover & Patient Medical Timeline | **Implemented** | Editable & doctor-approvable summaries |
| Smart Queue & Token Management + Appointments + Emergency Help + Feedback | **Implemented** | Queue-depth wait estimates; live emergency staff alert dispatch |
| Hospital Analytics & Resource Dashboard | **Implemented (Hybrid)** | Live DB de-identified analytics; bed capacity explicitly labelled **DEMONSTRATION DATA** |
| HL7 FHIR R4 Bundle Export & Structural Validator | **Implemented** | Generates & validates `Patient`, `Encounter`, `Condition` (`unconfirmed`), `Observation`, `AllergyIntolerance`, `MedicationStatement`, `DiagnosticReport`, `DocumentReference` |
| Offline-First IndexedDB Queue & Idempotent Sync | **Implemented** | Offline draft retention, alias normalization, duplicate sync prevention |
| Hash-Chained Audit Logging & Integrity Verification | **Implemented** | SHA-256 hash chain (`/api/admin/audit-logs/verify`) |
| ABHA / ABDM Integration | **Mock Prototype** | Demo OTP `123456`; live NHA/ABDM gateway calls disabled (`CAREBRIDGE_ABDM_MOCK_MODE=true`) |
| `faster-whisper`, Bhashini ASR/TTS, Optional LLM | **Optional / Config Stub** | Disabled by default via environment variables |
| Voice Biomarker Research Mode (Module 25) | **Disabled by Default** | `CAREBRIDGE_VOICE_BIOMARKER_RESEARCH_ENABLED=false`; requires ethics/regulatory approval |

---

## Local Installation & Execution

### 1. Backend (FastAPI + SQLite)

```bash
cd backend
python -m venv .venv

# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Startup automatically initializes `carebridge.db` and seeds 3 synthetic patient encounters, sample OCR documents, queue tokens, appointments, and demo staff accounts.

### 2. Frontend (React + Vite + Tailwind CSS)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` (Chrome or Edge recommended for browser Web Speech API).

---

## Demo Workflow & Synthetic Accounts

### Patient Kiosk Flow
1. **Landing / Welcome Page** → Click **Start Patient Check-In**.
2. **Language & Mode Selection** → Pick **English** or **हिन्दी** (or MR/GU/TA/TE/BN) and **Voice + Touch**.
3. **Patient Registration & Verification** → Try **New Registration**, **Returning Patient ID** (`CB-2026-1001`), or **Mock ABHA Verify** (`12-3456-7890-1234` + OTP `123456`).
4. **Consent Management** → Confirm required consents.
5. **Voice & Touch Symptom Intake** → Enter `"Chest pain for 2 hours"` + `"Sweating"` to observe deterministic slot skipping and live **Explainable Red-Flag Alert** triggering.
6. **Document Upload & OCR Preview** → Upload a `.txt` prescription/lab file or image, click **Review / Edit OCR**, and save human verification.
7. **Clinical Summary & Smart Token** → Confirm summary to receive an OPD token (e.g. `CAR-002`) and view the **Live Queue Board**, **Appointments**, or **Feedback** screens.

### Staff / Doctor / Admin Portal Demo Credentials
Click **Doctor / Admin Portal** in the header:
- **Doctor:** `dr.sharma` / `Doctor@123` (Cardiology — full clinical summary edit/approve, handover, CDS, timeline, FHIR R4 export, analytics, audit logs)
- **Doctor:** `dr.patel` / `Doctor@123` (General Medicine)
- **Front Desk Staff:** `staff.desk` / `Staff@123` (Queue/appointment/registration support; blocked from approving clinical summaries via RBAC)
- **Hospital Admin:** `admin.care` / `Admin@123` (Full queue control, hospital analytics, resources, hash-chained audit verification)

---

## Automated Tests

```bash
cd backend
pytest -v
```

Tests verify:
- Dialogue state transitions, slot skipping, validation, and offline clinical alias normalization.
- Red-flag rules, Hindi triggers, non-diagnostic disclaimers, and severity threshold boundaries (`8` vs `9`).
- Anti-hallucination clinical summary generation and HL7 FHIR R4 bundle validation.
- End-to-end API workflow: Mock ABHA, duplicate detection, consent rejection/acceptance, conversation resume, OCR entity extraction & human correction, smart token issuance, offline sync idempotency, emergency help, appointments, RBAC (`401`/`403`), handover approval, medical timeline, analytics, hash-chain verification, and logout token revocation.

---

## Security & Regulatory Work Required Before Production

1. **Transport & Storage Security:** Enforce HTTPS/TLS 1.3, encrypt database volumes/backups at rest, and rotate `CAREBRIDGE_SECRET_KEY` via a secrets manager.
2. **Authentication:** Upgrade prototype HMAC-JWT and in-memory token revocation to centralized OAuth2/OIDC with Redis-backed revocation and MFA.
3. **Clinical & Regulatory Approvals:** Complete India DPDP Act 2023, ABDM HIP/HIU sandbox certification, DISHA/HIPAA compliance audits, and CDSCO validation.
4. **Real OCR & ASR Integration:** Replace `placeholder_ocr` with validated OCR + clinician verification workflows and secure Bhashini/`faster-whisper` deployment if server-side ASR is needed.
# Minor-Project
# Minor-Project

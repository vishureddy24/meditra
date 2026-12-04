# MediTra AI — Evidence-First Clinical Intelligence Platform

MediTra AI is a full-stack healthcare intelligence, clinical NLP, and medication safety platform that converts medical reports, lab panels, discharge summaries, and prescriptions into structured clinical entities, standardized terminology codes, a patient-scoped Neo4j knowledge graph, deterministic drug interaction safety checks, and interactive patient/clinician dashboards.

> **Clinical Scope Notice:** MediTra AI is an informational and clinical decision-support aid. It is **not** a diagnostic tool, does not prescribe or alter medications, and does not replace evaluation by a qualified clinician.

---

## Table of Contents

1. [Monorepo Structure](#monorepo-structure)
2. [High-Level Architecture](#high-level-architecture)
3. [Core Subsystems](#core-subsystems)
4. [Frontend Routes & UI Stack](#frontend-routes--ui-stack)
5. [Backend API Endpoints](#backend-api-endpoints)
6. [Data Stores & Schemas](#data-stores--schemas)
7. [ML & NLP Benchmarks](#ml--nlp-benchmarks)
8. [Environment Configuration](#environment-configuration)
9. [Local Setup & Running Services](#local-setup--running-services)
10. [Restoring Gitignored Weights & Datasets](#restoring-gitignored-weights--datasets)
11. [Deployment Notes (Render)](#deployment-notes-render)
12. [Testing & Quality Verification](#testing--quality-verification)

---

## Monorepo Structure

```text
mediTra/
├── frontend/                     # React 18 + TypeScript + Vite + Tailwind CSS + Three.js SaaS UI
├── backend/                      # FastAPI primary async API (auth, OCR orchestration, safety, chat, pharmacy)
│   ├── app/
│   │   ├── api/                  # Firebase Auth middleware & REST route modules
│   │   ├── config/               # Pydantic Settings & Firebase Admin initialization
│   │   ├── database/             # Motor MongoDB collections/indexes & Neo4j graph driver
│   │   ├── layout/               # DocLayNet layout detector wrapper
│   │   ├── models/               # Pydantic data & response models + TF-IDF/LR DDI joblib artifacts
│   │   ├── ocr/                  # PaddleOCR-VL / PaddleOCR & Tesseract medical post-correction
│   │   ├── preprocessing/        # Image/PDF preprocessing utilities
│   │   ├── schemas/              # Request/response validation schemas
│   │   ├── services/             # Chat, RAG, Cloud Vision fallback, NER, standardization, safety, pharmacy
│   │   └── utils/                # Global FastAPI exception handlers
│   ├── models/medication_safety/ # Tracked TF-IDF + Logistic Regression DDI classifier artifacts
│   ├── scripts/                  # Dataset inspection & SQLite preprocessing scripts
│   └── tests/                    # 22 pytest unit & integration test modules
├── ml/                           # Fine-tuned Bio_ClinicalBERT Disease NER scripts, configs & standalone API
│   ├── api/                      # Standalone FastAPI NER service (ml.api.main:app on :8001)
│   ├── medical_ner_final/        # Tokenizer, label mappings & training config (weights gitignored)
│   ├── models/base/Bio_ClinicalBERT/ # Base model metadata/vocab (binary weights gitignored)
│   ├── notebooks/                # Colab training notebooks (NER_biobert.ipynb, medical_ner_training.ipynb)
│   ├── processed_data/ncbi_disease/  # Train/dev/test JSONL splits from NCBI Disease Corpus
│   └── scripts/                  # inspect_ncbi.py, prepare_ncbi.py, train_ner.py, evaluate_ner.py, test_api.py
├── doc_analysis_service/         # Standalone FastAPI OCR/layout microservice (:8000)
├── n8n/                          # Numbered Workflows 1–6 JSON definitions
├── automation/n8n/workflows/     # Additional exported n8n workflow definitions
├── scripts/ops/                  # Operational scripts (Indian medicine catalog seeder, n8n/DB sync helpers)
├── docs/                         # Architecture specification & OCR/NER audit reports
├── Review_3_Knowledge_Package/   # Comprehensive engineering audit package, figures & evaluation evidence
├── presentation_assets/          # Presentation deck and sample test output visuals
├── .env.example                  # Root environment variable template (placeholders only)
└── pytest.ini                    # Pytest root configuration (testpaths=backend/tests, pythonpath=backend)
```

---

## High-Level Architecture

```mermaid
flowchart LR
    UI["React + Vite Frontend\n(:5173)"] -->|"HTTPS + Firebase Bearer Token"| API["FastAPI Backend\n(:8080)"]

    API -->|"Report Upload Trigger"| N8N["n8n Workflows 1-6\n(:5678, Primary when reachable)"]
    API -->|"Cloud Fallback (PyMuPDF + Gemini Vision)"| Gemini["Google Gemini LLM / Vision"]
    N8N -->|"PDF / Layout / OCR / Persist"| API
    N8N -->|"NER Service (:8001)"| ML["Bio_ClinicalBERT NER\n(ml/medical_ner_final)"]

    API -->|"Terminology Lookup"| Terms["WHO ICD-11 / NLM RxNorm / LOINC"]
    API -->|"Evidence Lookup"| PubMed["NCBI PubMed E-utilities"]
    API -->|"Patient & Safety Store"| Mongo[("MongoDB Atlas")]
    API -->|"Clinical Knowledge Graph"| Neo4j[("Neo4j")]
    API -->|"DDI / DFI / CTD Engine"| SQLite[("medication_safety.db\n+ Joblib Classifier")]
```

### Sequential Report Processing Pipeline (`n8n/` Workflows 1–6 & Cloud Fallback)

1. **Workflow 1 — `Medical Report Processing Agent` (`n8n/Medical Report Processing Agent.json`):** Receives uploaded PDF/image reports, converts PDFs to page PNGs (`POST /pdf-to-png`), runs section layout detection (`POST /doclaynet-detect`), executes OCR (`POST /ocr-paddle` via PaddleOCR-VL / Tesseract fallback), cleans OCR text, and forwards structured text downstream.
2. **Workflow 2 — `Medical Entity Extraction Agent` (`n8n/workflow_2_medical_entity_extraction.json`):** Extracts disease entities via fine-tuned `Bio_ClinicalBERT` (`POST /api/ml/extract-diseases` or `ml/api/main.py`) with clinical assertion scoping and post-NER noise filtering.
3. **Workflow 3 — `Medical Standardization Agent` (`n8n/workflow_3_medical_entity_standardization.json`):** Resolves diseases, drugs, and lab tests against **WHO ICD-11**, **NLM RxNorm**, and **LOINC** APIs (`POST /api/v1/standardization`).
4. **Workflow 4 — `Patient Knowledge Graph Construction` (`n8n/workflow_4_patient_knowledge_graph.json`):** Merges patient, report, condition, symptom, medication, and lab nodes/edges into **Neo4j** (`POST /graph-construction`).
5. **Workflow 5 — `Final Persistence Agent` (`n8n/workflow_5_final_persistence.json`):** Persists OCR text, entities, rule-based health score analysis, and medication reconciliation into **MongoDB** (`POST /persist-report`) and dispatches Workflow 6.
6. **Workflow 6 — `Clinical Interaction Analysis Agent` (`n8n/workflow_6_clinical_interaction_analysis.json`):** Runs automated medication interaction screening (`drug_drug`, `drug_food`, `drug_disease`) with evidence provenance.
7. **Cloud-Native Fallback (`backend/app/services/cloud_report_processor.py`):** When `ENVIRONMENT` is non-development with a local `localhost`/`127.0.0.1` n8n URL—or when the n8n webhook is unreachable and `GEMINI_API_KEY` is configured—`processing_service.py` automatically processes PDFs (via `PyMuPDF`, capped at 5 pages) and images (via `Pillow`, resized to max `1800px` RGB) using **Gemini Vision**, syncs Neo4j graph nodes, and calls `persist_report`.

---

## Core Subsystems

### 1. Clinical AI Chatbot (`backend/app/services/chat_service.py` & `patient_context_service.py`)
- **Three-Mode Intent Routing (`classify_question_intent`):**
  1. **Verification Mode (`needs_medication_safety=True`):** Produces an authoritative 7-section clinical safety report (`Direct Clinical Summary & Verdict`, `Patient Exposure & Reconciliation Context`, `Severity vs. Evidence Quality Breakdown`, `Pharmacological Mechanism & Clinical Effect`, `Verified Citations & Exact Source Links`, `Validation Semantics & Scope Disclosure`, `Actionable Clinical Guidance & Safe Next Steps`) backed by `EvidenceCardItem`, `CitationItem`, and `SafetyMetadata`.
  2. **Direct Record Lookup Mode (`_is_direct_record_query`):** Returns concise structured summaries of active/historical medications, verified conditions, lab biomarkers, or profile demographics without unrelated DDI matrices.
  3. **Conversational & Analytical Q&A Mode:** Combines structured patient context, full sanitized/deduplicated report text (`_sanitize_report_text`), and local cosine-similarity RAG chunks (`rag_service.py` / `MEDICAL_KNOWLEDGE_BASE`) with **Gemini** (`_get_qa_system_instruction()`).
- **Chart-vs-User Verification Guard (`_CHART_VERIFICATION_RULE` & `_verify_user_claims_against_reports`):** Both system prompts and the offline deterministic fallback verify user-stated lab values, biomarkers (e.g., `p63`, `TTF-1`, `CK7`, `PD-L1`, `EGFR`, `ALK`, `Serum Creatinine Clearance`, cardiac biomarkers), vitals, and medications against the grounded report text—explicitly correcting contradictions or pending/undocumented results first.
- **Healthcare Safety Layer (`safety_layer.py`):** Detects red-flag emergency symptoms (e.g., chest pain, severe dyspnea, loss of consciousness) and medication-alteration questions, prepending urgent safety notices and appending mandatory non-diagnostic disclaimers.

### 2. Medication Reconciliation & Safety Engine (`backend/app/services/medication_safety/`)
- **6-Status Longitudinal Reconciliation (`medication_reconciliation_service.py`):** Tracks `CURRENTLY_PRESCRIBED`, `PATIENT_REPORTED`, `PROPOSED`, `UNCERTAIN`, `DISCONTINUED`, and `HISTORICAL` therapies while stripping non-pharmaceutical lab biomarkers (`is_lab_biomarker`) and OCR noise.
- **Deterministic Screening (`safety_engine.py`):**
  - **DDI (`ddi_service.py`):** O(1) canonical pair lookup against DrugBank records in SQLite (`medication_safety.db`), multi-ingredient combination expansion (e.g., Augmentin, Percocet), plus an auxiliary TF-IDF + Multinomial Logistic Regression mechanism classifier (`ddi_vectorizer.joblib`, `ddi_classifier.joblib`).
  - **DFI (`dfi_service.py`):** Screens drugs against food/dietary categories (alcohol, grapefruit, dairy/calcium, vitamin K, caffeine, tyramine, high-fat, potassium/salt, herbs/supplements).
  - **CTD Drug–Disease Contraindications (`drug_disease_service.py` & `evidence_source_service.py`):** Evaluates drug–disease associations with explicit **AERD / Samter's Triad** vs. ordinary asthma stratification (`Aspirin` + ordinary asthma is marked mechanistic association only; confirmed AERD is flagged as Major contraindication).
  - **PubMed Citation Verification (`pubmed_service.py`):** Interfaces with NCBI E-utilities with throttling, retry backoff, and relevance verification.

### 3. Indian Retail Pharmacy & Dispensing Gate (`backend/app/services/pharmacy/`)
- **Catalog Seeding:** `scripts/ops/seed_indian_medicine_catalog.py` ingests `data/updated_indian_medicine_data.csv` into `pharmacy_catalog` (`253,973` SKUs reported in `Review_3_Knowledge_Package/09_Results_and_Performance.md`, flagging `7,905` discontinued formulations) with salt normalization and RxNorm mapping; `catalog_data.py` provides curated fallback catalog items with 4-slot DailyMed media structure.
- **4-Rule Deterministic Dispensing Gate (`dispensing_service.py`):**
  1. OTC auto-approval (`requires_prescription == False`)
  2. Verified active prescription auto-approval (`CURRENTLY_PRESCRIBED`)
  3. Automatic rejection for unverified or discontinued prescriptions
  4. Prospective interaction safety screening (`PROPOSED_EXPOSURE`) before order completion
- **3D Storefront (`frontend/src/components/pharmacy/`):** Procedural 3D packaging viewer built with `three`, `@react-three/fiber`, and `@react-three/drei` (`Medicine3DViewer.tsx`, `Medicine3DModel.tsx`, `medicineTextureGenerator.ts`).

### 4. Multi-Role RBAC, Consent & Hospital Sharing
- **Roles:** `patient`, `doctor`, `hospital` / `staff`, `admin` (guarded via Firebase ID tokens and JWT session/OTP verification for admin login).
- **Doctor Verification & Consent:** Doctors apply via `/doctors/apply`, await admin review (`/admin/doctor-applications/{id}/review`), request access to patient records (`/access/request/{patient_identifier}`), and operate under explicit patient consent grants (`/consent/grant`, `/consent/revoke/{consent_id}`).
- **LinkedIn-Style Hospital Sharing (`/p/:patientSlug`):** Patients manage share slugs and access requests (`/patient/share-profile`, `/patient/share-slug`), allowing verified hospital personnel to view consented clinical records with audit trails (`clinical_access_audit`).

---

## Frontend Routes & UI Stack

**Core Stack (`frontend/package.json`):** React `18.2`, TypeScript `5.3`, Vite `5.0`, Tailwind CSS `3.4`, Framer Motion `11`, React Router DOM `6.21`, TanStack Query `5.17`, Axios `1.6`, Firebase Web SDK `10.7`, Recharts `2.12`, Three.js `0.160` + `@react-three/fiber` + `@react-three/drei`, Radix UI primitives, `react-markdown` + `remark-gfm`, Zod + React Hook Form.

| Route Pattern | Access Guard | Page Component |
| :--- | :--- | :--- |
| `/` | Public | `LandingPage` |
| `/login`, `/signup`, `/forgot-password`, `/phone-auth` | `PublicRoute` | Patient auth flows |
| `/admin/login` | `PublicRoute` | `AdminLoginPage` |
| `/doctor/login` | `PublicRoute` | `DoctorLoginPage` |
| `/verify-email` | Auth (unverified) | `EmailVerificationPage` |
| `/doctor/register`, `/doctor/pending`, `/doctor/rejected`, `/doctor/suspended` | `ProtectedRoute` | Doctor onboarding & status pages |
| `/dashboard` | `ProtectedRoute` + `patient` | `DashboardHome` (vitals, lab visualizers, meds, knowledge graph) |
| `/dashboard/upload` | `ProtectedRoute` + `patient` | `UploadReport` (real-time stage polling) |
| `/dashboard/history` | `ProtectedRoute` + `patient` | `ReportHistory` |
| `/dashboard/pharmacy` | `ProtectedRoute` + `patient` | `PharmacyStorePage` (with `Medicine3DViewer`) |
| `/dashboard/chat` | `ProtectedRoute` + `patient` | `ChatPage` (`ClinicalMarkdownViewer`, `EvidenceCard`, `SafetyOverviewBar`) |
| `/dashboard/profile`, `/dashboard/settings` | `ProtectedRoute` + `patient` | `ProfilePage`, `SettingsPage` |
| `/admin/dashboard` | `admin` | `AdminDashboard` |
| `/doctor/dashboard`, `/doctor/patient/:username` | `doctor` | `DoctorDashboard`, `DoctorPatientProfile` |
| `/p/:patientSlug` | Public route with backend RBAC/consent check | `HospitalPatientRecordPage` |

---

## Backend API Endpoints

Mounted in `backend/app/main.py` via `api_router` (prefix `/api/v1`) and top-level routers (`ml_router`, `chat_router`, `standardization_router`), plus health checks (`GET /`, `GET /health`):

| Router Module | Base Prefix | Endpoints |
| :--- | :--- | :--- |
| `auth_routes` | `/api/v1/auth` | `POST /login`, `GET /me` |
| `profile_routes` | `/api/v1/profile` | `GET /`, `POST /`, `PATCH /`, `DELETE /` |
| `dashboard_routes` | `/api/v1/dashboard` | `GET /`, `GET /full`, `GET /knowledge-graph` |
| `report_routes` | `/api/v1` | `POST /upload`, `GET /reports`, `GET /report/{report_id}`, `DELETE /report/{report_id}`, `POST /report/{report_id}/retry` |
| `process_report` | `/api/v1` | `POST /process-report/{report_id}`, `GET /report/{report_id}/status`, `GET /report/{report_id}/ocr`, `GET /report/{report_id}/layout`, `GET /report/{report_id}/tables` |
| `pipeline_routes` | `/api/v1` | `POST /pdf-to-png`, `POST /doclaynet-detect`, `POST /ocr-paddle`, `POST /graph-construction`, `POST /persist-report` |
| `medication_safety_routes` | `/api/v1/medication-safety` | `POST /ddi`, `POST /dfi`, `POST /drug-disease`, `POST /check`, `POST /reconcile`, `GET /reconciled`, `POST /analysis`, `GET /analysis/latest`, `GET /analysis/{analysis_id}` |
| `pharmacy_routes` | `/api/v1/pharmacy` | `GET /catalog`, `POST /verify-item`, `POST /orders`, `GET /orders/history` |
| `access_routes` | `/api/v1/access` | `POST /request/{patient_identifier}`, `GET /requests`, `POST /{access_id}/approve`, `POST /{access_id}/reject`, `DELETE /{access_id}`, `GET /active` |
| `consent_routes` | `/api/v1/consent` | `POST /grant`, `POST /revoke/{consent_id}` |
| `doctor_routes` | `/api/v1/doctors` | `POST /apply`, `GET /me`, `GET /profile/{username_or_id}`, `GET /patients`, `GET /patients/{patient_identifier}` |
| `hospital_routes` | `/api/v1/hospitals` | `POST /`, `POST /{hospital_id}/members/apply`, `POST /{hospital_id}/members/{user_id}/approve` |
| `appointment_routes` | `/api/v1/appointments` | `POST /`, `POST /{appointment_id}/confirm`, `POST /{appointment_id}/reject`, `POST /{appointment_id}/cancel` |
| `patient_share_routes` | `/api/v1` | `GET /patient/share-profile`, `PATCH /patient/share-slug`, `POST /patient/share-requests/{request_id}/approve`, `POST /patient/share-requests/{request_id}/decline`, `POST /patient/share-requests/{request_id}/revoke`, `POST /hospital/patients/{patient_slug}/request-access`, `GET /hospital/patients/{patient_slug}` |
| `admin_routes` | `/api/v1/admin` | `POST /request-otp`, `POST /resend-otp`, `POST /verify-otp`, `POST /logout`, `GET /doctors`, `GET /doctor-applications`, `POST /doctor-applications/{application_id}/review`, `PATCH /doctors/{doctor_id}/suspend`, `GET /audit-logs`, `GET /patients`, `GET /patients/{patient_id}`, `POST /patients`, `PUT /patients/{patient_id}`, `PATCH /patients/{patient_id}`, `DELETE /patients/{patient_id}`, `PATCH /patients/{patient_id}/suspend` |
| `chat_routes` | *(root)* | `POST /api/v1/chat`, `POST /api/chat`, `GET /api/v1/chat/history`, `GET /api/chat/history`, `DELETE /api/v1/chat/history/{conversation_id}` |
| `ml_routes` | *(root)* | `POST /api/ml/extract-diseases`, `GET /api/ml/health`, `GET /api/v1/reports/{report_id}/entities` |
| `standardization_routes` | *(root)* | `POST /api/v1/standardization`, `POST /api/v1/standardization/entity` |

*Note:* The standalone services `ml/api/main.py` (`:8001`) and `doc_analysis_service/main.py` (`:8000`) provide modular microservice endpoints (`POST /extract/entities`, `/pdf-to-png`, `/doclaynet-detect`, `/crop-regions`, `/ocr-paddle`, `/biobert-extract`, `/save-records`) used when deploying OCR/NER outside the primary API process.

---

## Data Stores & Schemas

### 1. MongoDB (`backend/app/database/collections.py` & `indexes.py`)
The `meditra` database manages 27 collections:
- **Identity & Auth:** `users`, `patient_profiles`, `sessions`, `mfa_credentials`, `admin_otps`, `rate_limits`, `n8n_service_credentials`
- **Reports & Extraction:** `reports`, `analysis_jobs`, `medical_entities`, `standardized_medical_entities`, `features`, `recommendations`, `medicine_reminders`
- **Safety, Chat & Knowledge:** `chat_history`, `chat_conversations`, `medication_reconciliation_history`, `patient_interaction_analyses`, `interaction_evidence`, `interaction_audit_logs`
- **Pharmacy:** `pharmacy_catalog`, `pharmacy_orders`, `pharmacy_audit_logs`
- **Clinical Sharing, Doctors & Hospitals:** `doctor_applications`, `hospitals`, `hospital_members`, `appointments`, `consent_records`, `patient_doctor_access`, `report_access_grants`, `hospital_patient_access`, `clinical_access_audit`, `audit_logs`, `notifications`

### 2. Neo4j Clinical Knowledge Graph (`backend/app/database/neo4j_connection.py`)
- **Node Labels:** `Patient`, `MedicalReport`, `Disease` (`UnmappedDisease`), `Symptom`, `Medicine` (`UnmappedMedicine`), `LabResult`, `MedicationExposure`, `Allergy`
- **Relationships:** `(:Patient)-[:HAS_REPORT]->(:MedicalReport)`, `[:DOCUMENTS {mention_id}]`, `[:HAS_ACTIVE_DISEASE]`, `[:REPORTS_SYMPTOM]`, `[:EXPERIENCES_SYMPTOM]`, `[:PRESCRIBES]`, `[:TAKES]`, `[:CONTAINS_RESULT]`, `[:HAS_MEDICATION]`, `[:DOCUMENTS_MEDICATION]`, `[:REFERENCES_MEDICINE]`, `[:HAS_ALLERGY]`
- If Neo4j is unconfigured or offline, graph reads/writes fall back gracefully to MongoDB-backed representations.

### 3. SQLite Medication Safety Database (`backend/data/processed/medication_safety.db`)
Verified counts from `backend/data/processed/preprocessing_summary.json` (generated by `backend/scripts/preprocess_data.py`, gitignored due to size):
- **DDI:** `191,541` raw rows -> `191,135` canonical pairs across 8 mechanism classes
- **DFI:** `1,423` drugs, `2,512` dietary/food instructions across 11 categories (alcohol, grapefruit, dairy/calcium, vitamin K, caffeine, tyramine, herbs/supplements, etc.)
- **CTD:** `9,831,724` raw rows scanned -> `948,153` indexed chemical–disease records (`109,493` curated direct evidence + `838,660` inferred high-confidence rows)

---

## ML & NLP Benchmarks

The figures below are verified directly against training logs (`bio_clinicalbert_colab_training_summary.txt`), `ddi_evaluation_report.json`, and `Review_3_Knowledge_Package/09_Results_and_Performance.md`:

| Component | Dataset / Split | Verified Metrics |
| :--- | :--- | :--- |
| **`Bio_ClinicalBERT` Disease NER** (`ml/medical_ner_final/`) | NCBI Disease Corpus (`593` train / `100` dev / `100` test docs; BIO labels `O`, `B-DISEASE`, `I-DISEASE`; 5 epochs, lr `2e-5`, max len `128`, Tesla T4) | Best Dev F1: **`0.7417`**; Held-out Test Precision: **`0.7016`**, Recall: **`0.8657`**, F1: **`0.7751`**, Token Acc: **`0.9673`** |
| **DDI Mechanism Classifier** (`backend/models/medication_safety/`) | DrugBank `191,135` pairs (TF-IDF `12,000` 1–2 ngrams + Multinomial Logistic Regression `C=2.0`, 8 classes) | Stratified Test Acc / Macro-F1: **`1.0000`** / **`1.0000`** (`100%` template overlap); Drug-Disjoint Test (`71,774` pairs): Acc **`0.9998`**, Macro-F1 **`0.9990`**; Unseen-Template Audit (`24,601` rows, 18 templates): Acc **`0.6989`**, Macro-F1 **`0.3681`** |
| **OCR Pipeline (300 DPI PDF vs. 72 DPI Capture)** | Synthetic multi-section reports (`TEST-RPT-001` 300 DPI PDF; `test_report.png` 72 DPI screen capture) | 300 DPI PDF (after `--psm 4`, `scale=1.0`, Page-2 merge fix): **`0.00%` CER / `0.00%` WER**, `12/12` numeric fields; 72 DPI capture: CER **`40.73%` -> `24.39%`**, WER **`66.44%` -> `29.67%`** |
| **Terminology Standardization** | 10-case live `/api/v1/standardization` suite | **`10/10` (`100%`)** resolved (WHO ICD-11, RxNorm, LOINC) with noise rejection |

---

## Environment Configuration

Use `.env.example` as a template. Keep real credentials strictly out of Git.

### Backend (`backend/.env`)

| Variable | Description / Default (`settings.py`) |
| :--- | :--- |
| `MONGODB_URI`, `MONGODB_DB_NAME` | MongoDB connection string (default db: `meditra`) |
| `FIREBASE_SERVICE_ACCOUNT_PATH` | Path to Firebase Admin SDK JSON (default `./firebase-service-account.json`; auto-falls back to `/etc/secrets/firebase-service-account.json`) |
| `FIREBASE_SERVICE_ACCOUNT_JSON` | Optional raw JSON string for cloud platforms without secret files |
| `UPLOAD_DIRECTORY`, `STORAGE_ROOT` | Local report upload/storage paths (default `./uploads`, `./storage`) |
| `ALLOWED_ORIGINS` | Comma-separated CORS origins (must include frontend origin in production) |
| `ENVIRONMENT` | `development` or `production` (disables `/docs` & `/redoc` in production) |
| `JWT_SECRET`, `ADMIN_EMAIL` | Admin OTP JWT signing secret and authorized admin email |
| `ANALYSIS_PROVIDER`, `N8N_WEBHOOK_URL`, `N8N_WORKFLOW_6_WEBHOOK_URL` | `rules` / `gemini` / `openai`, plus n8n webhook URLs |
| `GEMINI_API_KEY`, `GEMINI_MODEL_NAME` | Google Gemini key and model (default `gemini-2.5-flash`) |
| `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`, `NEO4J_DATABASE` | Neo4j Bolt/Aura URI and credentials (leave `NEO4J_URI` blank in cloud if Neo4j is unused) |
| `WHO_ICD_CLIENT_ID`, `WHO_ICD_CLIENT_SECRET` | WHO ICD-11 OAuth credentials |
| `LOINC_USERNAME`, `LOINC_PASSWORD` | Regenstrief LOINC API credentials |
| `NCBI_TOOL`, `NCBI_EMAIL`, `NCBI_API_KEY` | NCBI PubMed E-utilities identification & rate-limit key |
| `SMTP_*` / `RESEND_API_KEY` | Email delivery for admin OTP & notifications |

### Frontend (`frontend/.env`)

- `VITE_FIREBASE_API_KEY`, `VITE_FIREBASE_AUTH_DOMAIN`, `VITE_FIREBASE_PROJECT_ID`, `VITE_FIREBASE_STORAGE_BUCKET`, `VITE_FIREBASE_MESSAGING_SENDER_ID`, `VITE_FIREBASE_APP_ID`, `VITE_FIREBASE_MEASUREMENT_ID`
- `VITE_API_BASE_URL` — Backend origin (`http://localhost:8080` locally; `/api/v1` is appended automatically by `frontend/src/services/apiClient.ts` if omitted)
- `VITE_RECAPTCHA_SITE_KEY` — Optional reCAPTCHA key if enabled

### Document Analysis Service (`doc_analysis_service/.env`)

- `MONGODB_URL`, `DATABASE_NAME` (`doc_analysis_service` uses `MONGODB_URL` / `DATABASE_NAME`, distinct from `backend`'s `MONGODB_URI` / `MONGODB_DB_NAME`).

---

## Local Setup & Running Services

### Prerequisites
- Python `3.11+` (local dev verified with Python `3.13`)
- Node.js `18+` & npm
- MongoDB Atlas (or local MongoDB) + Firebase project (Auth enabled)
- Optional for full local workflow mode: Neo4j, n8n (`:5678`), Tesseract OCR binary on `PATH`

### 1. Create Virtual Environment & Install Backend Dependencies
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
```
*(To also run local PyTorch/Transformers `Bio_ClinicalBERT` NER inference and training scripts, install `pip install -r ml\requirements.txt`.)*

Place your Firebase Admin key at `backend/firebase-service-account.json`.

### 2. Start Backend API (`:8080`)
```powershell
Set-Location backend
..\.venv\Scripts\python.exe -u -m uvicorn app.main:app --host 127.0.0.1 --port 8080
```
Health check: `http://127.0.0.1:8080/health`

### 3. Start Frontend (`:5173`)
```powershell
Set-Location frontend
npm install
npm run dev -- --port 5173
```
Vite proxies `/api/*` requests to `http://127.0.0.1:8080`.

### 4. Optional Microservices & Catalog Seeding
```powershell
# Standalone Bio_ClinicalBERT NER service (:8001)
.\.venv\Scripts\python.exe -m uvicorn ml.api.main:app --host 0.0.0.0 --port 8001

# Standalone Doc Analysis OCR/Layout microservice (:8000)
Set-Location doc_analysis_service
..\.venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000

# Seed Indian pharmacy catalog CSV into MongoDB (optional)
.\.venv\Scripts\python.exe scripts\ops\seed_indian_medicine_catalog.py
```

---

## Restoring Gitignored Weights & Datasets

To keep the repository under GitHub's 100 MB file limit, large model binaries (`*.safetensors`, `*.bin`, `*.pt`, `*.onnx`, `*.h5`) and raw/processed dataset folders (`data/`, `backend/data/`) are excluded via `.gitignore`.

1. **Bio_ClinicalBERT NER Weights:** See [`ml/README.md`](ml/README.md) for commands to download `emilyalsentzer/Bio_ClinicalBERT` into `ml/models/base/Bio_ClinicalBERT` and retrain or restore `ml/medical_ner_final/model.safetensors` (~411 MB). *(Note: `ml/api/main.py` reads from `ml/models/medical_ner`, whereas `backend/app/services/disease_ner_service.py` reads from `ml/medical_ner_final`.)*
2. **Medication Safety SQLite Database (`backend/data/processed/medication_safety.db`):** Rebuild from raw DrugBank/DFI/CTD datasets via `backend/scripts/preprocess_data.py` when running full offline safety DB lookups locally.

---

## Deployment Notes (Render)

The repository is structured for split static frontend + Python backend deployment (e.g., Render):

1. **Frontend Static Site (`frontend/`):**
   - Root Directory: `frontend`
   - Build Command: `npm install && npm run build`
   - Publish Directory: `dist`
   - Environment Variables: `VITE_*` keys only (`VITE_API_BASE_URL` pointing to your backend `https://<backend>.onrender.com`)
   - Add an SPA rewrite rule (`/*` -> `/index.html`, Action: `Rewrite`) and register the deployed domain under **Firebase Console -> Authentication -> Settings -> Authorized domains**.
2. **Backend Web Service (`backend/`):**
   - Root Directory: `backend`
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Health Check Path: `/health`
   - Secret File: upload `firebase-service-account.json` (mounted at `/etc/secrets/firebase-service-account.json`) or set `FIREBASE_SERVICE_ACCOUNT_JSON`.
   - Set `ENVIRONMENT=production`, include the live frontend origin in `ALLOWED_ORIGINS`, set a strong `JWT_SECRET`, and note that heavy PyTorch/PaddleOCR packages are intentionally omitted from `backend/requirements.txt` (with lazy import guards and Gemini Vision cloud fallback enabled) so the service boots within a 512 MB RAM tier.

---

## Testing & Quality Verification

`pytest.ini` configures `testpaths = backend/tests` and `pythonpath = backend`.

```powershell
# Run backend test suites from repository root
.\.venv\Scripts\python.exe -m pytest backend\tests -v

# Run targeted offline clinical hygiene & chat verification tests (skipping live NCBI PubMed HTTP test)
.\.venv\Scripts\python.exe -m pytest backend\tests\test_clinical_hygiene_and_chat_modes.py -k "not test_two_mode_chatbot" -v

# Frontend type-checking and production bundle verification
Set-Location frontend
npx tsc --noEmit
npm run build
```

*Note:* Some tests in `backend/tests/` (such as `test_two_mode_chatbot_direct_vs_verification_and_hygiene`, `test_pubmed_service.py`, `test_icd11.py`, `test_loinc.py`, `test_rxnorm.py`, and `test_pipeline_ocr_route.py`) exercise external APIs (NCBI PubMed, WHO ICD-11, LOINC, RxNav) or require local datasets (`medication_safety.db`) / OCR binaries to run end-to-end.

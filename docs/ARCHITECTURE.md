# MediTra AI - Architecture & System Design Specification

## 1. System Overview

**MediTra AI** is a secure, full-stack medical report analysis and healthcare platform. Patients upload medical reports (lab tests, prescriptions, radiology summaries, discharge summaries), which are processed through automated OCR and a fine-tuned clinical machine learning model to extract medical entities (diseases, conditions) and present structured insights, suggestions, and a clear non-diagnostic clinical disclaimer.

The platform provides role-based access for four distinct user roles:
- **Patient**: Default role upon registration. Uploads reports, views entity extractions, manages consent grants, and schedules appointments.
- **Doctor**: Requires explicit admin verification before activation. Reviews patient reports granted via consent, views clinical insights, and manages patient appointments.
- **Hospital Staff**: Manages hospital workflow and patient report indexing.
- **Admin**: Manages system users, verifies doctor license credentials, and reviews audit logs.

---

## 2. High-Level Architecture Diagram

```mermaid
graph TD
    Client["React + TypeScript Frontend\n(Vite - Port 5173)\n[Patient / Doctor / Admin UI]"]
    
    subgraph Core Services
        FastAPI["FastAPI Primary Backend\n(Port 8080)\n[Auth, Security, RBAC, Reports, Consent]"]
        DocService["Doc Analysis Service\n(Port 8000)\n[PaddleOCR / Tesseract / PDF Processing]"]
        N8N["n8n Orchestration Engine\n(Port 5678)\n[Workflow 1 & Workflow 2 Pipeline]"]
    end

    subgraph Machine Learning Engine
        BioBERT["Bio_ClinicalBERT ML Engine\n(medical_ner_final)\n[Sliding-Window Disease NER]"]
    end

    subgraph Storage Layer
        MongoDB[("MongoDB Database\n(mediTra DB)\n[Users, Reports, Entities, Consent, Audit]")]
    end

    Client -->|REST API + HttpOnly JWT Cookie| FastAPI
    FastAPI -->|MongoDB Driver| MongoDB
    
    FastAPI -->|HTTP Process Request| DocService
    DocService -->|Cleaned OCR Text| FastAPI
    
    FastAPI -->|Workflow 2 NER Inference| BioBERT
    BioBERT -->|Extracted DISEASE Entities| FastAPI
    FastAPI -->|Save Entities| MongoDB
    
    FastAPI <-->|Webhook Events| N8N
    N8N -->|Trigger OCR| DocService
    N8N -->|Trigger NER| BioBERT
```

---

## 3. Directory & Repository Structure

```
mediTra/
├── ARCHITECTURE.md                 # System architecture and design specification
├── backend/                        # FastAPI Primary Backend Service (Port 8080)
│   ├── app/
│   │   ├── api/
│   │   │   └── routes/             # REST Endpoints (auth, reports, ml_routes, etc.)
│   │   ├── core/                   # Security, DB connection, settings
│   │   ├── db/                     # MongoDB collection accessors
│   │   ├── models/                 # Pydantic data schemas
│   │   └── services/               # Disease NER engine, report processing
│   ├── scratch/                    # Test suites (e.g. test_workflow2_ner.py)
│   └── run.py                      # FastAPI server runner
├── doc_analysis_service/           # Document OCR Microservice (Port 8000)
│   ├── main.py                     # Microservice entry point
│   ├── crop_service.py             # Bounding box region crop service
│   ├── save_record_service.py      # Microservice record helper
│   └── services/                   # Tesseract & PaddleOCR engines
├── medical_ner_final/              # Fine-Tuned Bio_ClinicalBERT Model Weights & Config
│   ├── config.json                 # HuggingFace model configuration
│   ├── label_config.json           # ID to label mapping (0: O, 1: B-DISEASE, 2: I-DISEASE)
│   ├── model.safetensors           # Model weights tensor file
│   └── tokenizer.json              # Tokenizer vocabulary and config
├── n8n/                            # n8n Orchestration Workflow Definitions
│   ├── workflow_1_medical_report_processing.json
│   ├── workflow_2_medical_entity_extraction.json
│   └── Medical Report Processing Agent.json
├── notebooks/                      # ML Training Notebooks
│   └── NER_biobert.ipynb           # Google Colab fine-tuning notebook for Bio_ClinicalBERT
├── src/                            # React + TypeScript + Tailwind CSS Frontend
│   ├── components/                 # UI components (Header, Footer, Modals)
│   ├── pages/                      # Page views (Dashboard, ReportHistory, DoctorVerification)
│   ├── services/                   # API client modules (reportService.ts, authService.ts)
│   └── App.tsx                     # React Router application entry point
├── dataset/                        # NCBI Disease Corpus & benchmark datasets
└── uploads/                        # Local report file upload storage
```

---

## 4. Core Workflow Pipelines

### Workflow 1: Medical Report OCR & Document Processing
1. **Upload**: Patient uploads a PDF or image medical report via React frontend (`POST /api/v1/reports/upload`).
2. **Processing**: The request is routed to `doc_analysis_service` (Port 8000), which runs PaddleOCR/Tesseract to extract raw text and bounding boxes.
3. **Cleaning**: Extracted text is cleaned (`cleaned_ocr`) and stored in `medical_reports` collection.
4. **Handoff**: Upon completion of Workflow 1, execution automatically triggers Workflow 2 (Disease NER).

### Workflow 2: Bio_ClinicalBERT Disease Named Entity Recognition (NER)
1. **Model Loading**: The fine-tuned `emilyalsentzer/Bio_ClinicalBERT` model is loaded **ONCE** at FastAPI startup via `AutoModelForTokenClassification` and `AutoTokenizer` from `medical_ner_final/`.
2. **Sliding-Window Tokenization**: To handle reports longer than BERT's 128-token limit without truncating text or dropping boundary entities, input text is processed using sliding word windows (`max_words_per_chunk=80`, `word_overlap=20`) with preserved `[CLS]` and `[SEP]` context.
3. **Token Classification**: Predicts token labels (`0: O`, `1: B-DISEASE`, `2: I-DISEASE`).
4. **Span Reconstruction & Alignment**: Subword tokens are mapped back to character offsets in original text (`text[start:end]`). Entity confidence is computed as the minimum token confidence across the span.
5. **Persistence**: Extracted disease entities are deduplicated and saved to the `medical_entities` MongoDB collection.

### Workflow 3: Clinical Insights & Disclaimers
1. **Entity Aggregation**: Aggregates detected diseases and report context.
2. **Non-Diagnostic Disclaimer**: Every UI output and API response includes a prominent, legally mandated disclaimer:
   > *“The AI output provided by MediTra AI is for informational purposes only, is not a diagnostic tool, and does not replace evaluation by a qualified medical professional.”*

---

## 5. Security, Auth & RBAC Architecture

### 1. User Roles & Default Assignment
- New users are registered as **`patient`** by default.
- Roles sent from the frontend request body are explicitly ignored or rejected on the backend.
- Role escalation (e.g., to `doctor`, `hospital_staff`, `admin`) requires server-side administrative action.

### 2. Doctor License Verification System
- Selecting "Doctor" during registration creates a profile with `verification_status: "PENDING"`.
- The user **cannot access doctor functionalities** (patient records, clinical tools) until an Admin verifies their medical license, institution, and credentials.
- Upon Admin approval (`POST /api/v1/admin/verify-doctor`), `verification_status` updates to `"APPROVED"` and the active role becomes `doctor`.

### 3. Server-Side Session & MFA Security
- Server manages active sessions in the `sessions` collection.
- Raw session tokens are stored in `Secure`, `HttpOnly`, `SameSite=Lax` cookies; only SHA-256 token hashes are saved in MongoDB.
- Session revocation occurs on logout, idle timeout, account suspension, role change, or MFA configuration updates.
- MFA authentication timestamp (`mfa_authenticated_at`) is enforced for privileged actions.

### 4. Patient Consent & Access Controls
- Patient reports are strictly private to the owner patient by default.
- Doctors request access via `consent_requests`. Patients explicitly grant access by creating a `report_access_grants` record.
- **Grant Validation**: Access grants use standard indexes on `expires_at` (no TTL deletion to preserve complete audit history). Authorization checks evaluate:
  ```
  grant.starts_at <= NOW  AND  grant.expires_at > NOW  AND  grant.revoked_at IS NULL  AND  grant.status == "active"
  ```

---

## 6. MongoDB Database Schema Specifications

| Collection | Key Fields | Purpose |
| :--- | :--- | :--- |
| **`users`** | `_id`, `email`, `password_hash`, `role`, `verification_status`, `is_active`, `mfa_enabled`, `created_at` | Core user identity & verification status |
| **`reports`** | `_id`, `patient_id`, `file_name`, `file_path`, `upload_date`, `status` | File metadata for uploaded medical reports |
| **`medical_reports`** | `_id`, `report_id`, `patient_id`, `raw_ocr`, `cleaned_ocr`, `processed_at` | OCR text extraction records (Workflow 1) |
| **`medical_entities`** | `_id`, `report_id`, `patient_id`, `entities` (`entity`, `type`, `start`, `end`, `confidence`), `model_version`, `created_at` | Disease NER extracted entities (Workflow 2) |
| **`doctor_verifications`** | `_id`, `user_id`, `license_number`, `medical_board`, `document_urls`, `status` (`PENDING`, `APPROVED`, `REJECTED`), `reviewed_by` | Credentials for doctor verification |
| **`report_access_grants`**| `_id`, `report_id`, `patient_id`, `doctor_id`, `starts_at`, `expires_at`, `status`, `revoked_at`, `created_at` | Patient consent access grants |
| **`appointments`** | `_id`, `patient_id`, `doctor_id`, `scheduled_at`, `status`, `notes` | Patient-Doctor appointment bookings |
| **`sessions`** | `_id`, `user_id`, `token_hash`, `created_at`, `last_activity_at`, `expires_at`, `revoked_at`, `mfa_authenticated_at` | Server-Side session tracking |
| **`audit_logs`** | `_id`, `user_id`, `action`, `resource`, `ip_address`, `timestamp` | Immutable compliance and audit log |

---

## 7. Key Microservice API Endpoints

### FastAPI Backend (`http://localhost:8080`)
- `POST /api/v1/auth/register` — Register new user (Default role: patient)
- `POST /api/v1/auth/login` — Authenticate and issue HttpOnly session cookie
- `POST /api/v1/ml/extract-diseases` — Run Bio_ClinicalBERT Disease NER on text snippet
- `GET /api/v1/ml/health` — Check ML model loading status & device (CPU/CUDA)
- `GET /api/v1/reports/{report_id}/entities` — Retrieve stored disease entities for a report
- `POST /api/v1/admin/verify-doctor` — Approve or reject doctor verification request

### Doc Analysis Microservice (`http://localhost:8000`)
- `POST /process-report` — Perform OCR and text extraction on uploaded report document
- `POST /crop-regions` — Crop bounding box image regions from medical document pages

---

## 8. Service Launch & Operations Guide

### 1. Primary FastAPI Backend (Port 8080)
```powershell
cd backend
..\.venv\Scripts\python run.py
```

### 2. Document Analysis Microservice (Port 8000)
```powershell
cd doc_analysis_service
$env:PYTHONUNBUFFERED="1"
..\.venv\Scripts\python main.py
```

### 3. Vite React Frontend (Port 5173)
```powershell
npm run dev
```

### 4. Verification & Testing Suite
```powershell
python backend/scratch/test_workflow2_ner.py
```

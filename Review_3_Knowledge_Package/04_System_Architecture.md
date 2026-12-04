# 04 — Complete System Architecture

## 1. Architectural Evolution & Verified Runtime Topology
MediTra AI is structured as a modular **multi-tier SaaS monorepo** (`frontend/`, `backend/`, `ml/`, `n8n/`, `automation/`, `scripts/`, `data/`).
*(Historical Note: Earlier Review 2 docs referenced `doc_analysis_service` on Port `8000` and Vite at root `src/`. In the active latest codebase verified on **2026-12-03**, OCR/DocLayNet routes live inside FastAPI `:8080` [`pipeline_routes.py`], image cropping runs as a dedicated microservice on Port `8001` [`backend/crop_service/main.py`], and the React SPA lives cleanly in `frontend/` `:5173`, proxying `/api` to `http://127.0.0.1:8080`.)*

### Verified Runtime Components & Ports
| Service / Tier | Implementation Path | Port / Protocol | Runtime Status (2026-12-03) |
|---|---|---|---|
| **Frontend Web App (React 18 + TS + Vite)** | `frontend/` (`vite.config.ts`) | `http://127.0.0.1:5173` (HTTP) | **Implemented & Verified** (`npx tsc --noEmit` exit `0`, Vite preview active) |
| **FastAPI Core Gateway & AI/Safety Backend** | `backend/app/main.py` | `http://127.0.0.1:8080` (HTTP) | **Implemented & Running** (`/health` returns `200`, `/api/v1/auth/me` returns `401` unauth) |
| **Crop Microservice (Region Slicing)** | `backend/crop_service/main.py` | `http://127.0.0.1:8001` (HTTP) | **Implemented & Running** (`POST /crop-regions`, `/health`) |
| **n8n Workflow Orchestrator** | `n8n/` & `automation/n8n/workflows/` | `http://127.0.0.1:5678` (HTTP) | **Implemented** (Workflows 1–6 authored; n8n runtime optional/external daemon) |
| **MongoDB Atlas (`meditra` DB)** | `backend/app/database/connection.py` | TLS SRV + DNS fallback | **Connected & Verified** (`26+` defined collections, `253,973` `pharmacy_catalog` docs) |
| **Neo4j Graph DBMS (Enterprise / Aura)** | `backend/app/database/neo4j_connection.py` | `bolt://127.0.0.1:7687` | **Connected with Graceful Fallback** (buffers in MongoDB if offline) |
| **Local Pharmacology SQLite DB** | `backend/data/processed/medication_safety.db` | Embedded file (`296 MB`) | **Verified Read-Only Runtime Store** (`ddi_interactions`, `dfi_interactions`, `ctd_evidence`) |

---

## 2. High-Level Implemented Architecture Diagram

```mermaid
flowchart TB
    subgraph Client ["Tier 1: Frontend Presentation Layer (React 18 + TypeScript + Three.js :5173)"]
        UI_Pub["Public Pages & Explainer\n(/, /login, /signup, MechanismExplainer)"]
        UI_Pat["Patient Workspace (/dashboard/*)\nHome KPIs, Upload, History/Labs, AI Chat,\n3D Pharmacy Store, Settings (/p/:slug)"]
        UI_Clin["Doctor, Hospital (/p/:slug) & Admin Portals"]
    end

    subgraph API ["Tier 2: FastAPI Core Backend (:8080)"]
        MW["Auth & Middleware\n(Firebase JWT / HttpOnly session_token / RBAC /\nn8n Body Sanitizer / Rate Limiter)"]
        R_Core["Core REST Routers\n(auth, profile, reports, upload, processing, dashboard)"]
        R_Safety["Clinical Safety & Chat Routers\n(/medication-safety/*, /chat, /pharmacy/*, /hospital/patients/*)"]
        R_Pipe["Pipeline AI Micro-Routes\n(/pdf-to-png, /doclaynet-detect, /ocr-paddle,\n/ml/extract-diseases, /standardization, /graph-construction, /persist-report)"]
    end

    subgraph Orch ["Tier 3: n8n Agentic Orchestration (:5678)"]
        WF1["WF1: Medical Report Processing Agent\n(33 nodes)"]
        WF2["WF2: Disease NER (9 nodes)"]
        WF3["WF3: Standardization (8 nodes)"]
        WF4["WF4: Knowledge Graph (9 nodes)"]
        WF5["WF5: Final Persistence (8 nodes)"]
        WF6["WF6: Clinical Interaction Screening (11 nodes)"]
        WF1 --> WF2 --> WF3 --> WF4 --> WF5 --> WF6
    end

    subgraph ML_AI ["Tier 4: AI / ML & Pharmacovigilance Engines"]
        DocNet["DocLayNet (Aryn Deformable DETR)\n+ Header/Band/Column Gap Recovery\n+ Crop Service (:8001)"]
        OCR["Dual OCR: PaddleOCR-VL-1.6 (0.9B)\n+ Tesseract PSM 4/3 Fallback"]
        BioBERT["Fine-Tuned Bio_ClinicalBERT\n(ml/medical_ner_final) + NegEx Assertions"]
        Std["WHO ICD-11 | NLM RxNorm | LOINC 2.82"]
        Safe["MedicationSafetyEngine\n(6-Status Reconciler + DDI ML + Evidence Registry)"]
        Chat["2-Mode Chatbot (Gemini 2.5 Flash + TF-RAG\n+ Clinical Guardrails + 7-Part Builder)"]
    end

    subgraph Data ["Tier 5: Persistent Storage & External APIs"]
        Mongo[("MongoDB Atlas (meditra)\nusers, reports, medical_entities,\nstandardized_medical_entities,\nmedication_reconciliation_history,\npatient_interaction_analyses,\ninteraction_evidence, chat_conversations,\npharmacy_catalog (253,973), pharmacy_orders,\nhospital_patient_access, clinical_access_audit")]
        Neo[("Neo4j Knowledge Graph\nTenant Nodes: Patient, MedicalReport,\nMedicationExposure, PatientInteractionAnalysis\nShared Concepts: Disease, Medicine, Food,\nInteraction, InteractionEvidence")]
        SQLite[("SQLite medication_safety.db\nDDI (191,135) | DFI (2,512) | CTD (948,153)")]
        Ext["External Live APIs\nNCBI PubMed/PMC BioC | WHO ICD-11\nNLM RxNav | DailyMed SPL v2 | Firebase"]
    end

    Client -->|HTTPS REST + Vite /api Proxy| MW
    MW --> R_Core & R_Safety & R_Pipe
    R_Core -->|Async Webhook| WF1
    WF1 <-->|Pipeline HTTP| R_Pipe
    R_Pipe --> DocNet & OCR & BioBERT & Std
    WF5 -->|Reconcile + Trigger| WF6
    WF6 --> Safe
    R_Safety --> Safe & Chat
    Safe --> SQLite & Ext & Mongo & Neo
    Chat --> Mongo & Neo & Safe & Ext
    R_Core --> Mongo & Neo
```

---

## 3. Low-Level Subsystem Architectures

### 3.1 Frontend Architecture (`frontend/src/`)
- **State & Auth (`contexts/AuthContext.tsx`, `ThemeContext.tsx`, `@tanstack/react-query`):** Firebase Auth SDK (`src/lib/firebase.ts`) mints ID tokens synced with `POST /api/v1/auth/login` and `GET /api/v1/auth/me` (`apiClient.ts` injects Bearer JWTs + `withCredentials: true`).
- **Route Guards (`routes/ProtectedRoute.tsx`, `PublicRoute.tsx`, `RoleProtectedRoute.tsx`):** Enforces authentication, email verification, doctor verification states (`/doctor/pending`, `/rejected`, `/suspended`), admin OTP routes (`/admin`), and public/hospital-gated `/p/:patientSlug`.
- **Specialized Visualizers:**
  - `components/chat/` (`EvidenceCard`, `SafetyOverviewBar`, `NotFoundDisclosureBanner`, `ClinicalMarkdownViewer`)
  - `components/pharmacy/` (`Medicine3DViewer`, `Medicine3DModel`, `medicineTextureGenerator`, `MedicationGalleryModal`)
  - `components/dashboard/KnowledgeGraphExplorer.tsx` (2-hop radial explorer) & `components/explainer/` (`ClinicalMechanismExplainer`, `InteractiveLabVisualizer`).

### 3.2 Authentication & Security Architecture (`backend/app/api/auth/middleware.py`)
Three sequential credential resolvers in `get_current_user`:
1. Stateful `session_token` HttpOnly cookie validated via `sessions` collection.
2. `admin_session` HS256 JWT cookie (`jwt_secret`) verified against configured admin OTP flow.
3. Firebase ID Token `Authorization: Bearer <token>` verified via `firebase_admin.auth.verify_id_token()`, provisioning/syncing MongoDB `users` & `patient_profiles` via `get_or_create_user()`.
- **Hospital-Only Role Guard (`require_verified_hospital_personnel`):** Blocks unauthenticated callers and non-hospital roles (including `patient`) from `/api/v1/hospital/patients/{patient_slug}` with `HTTP 403`.
- **n8n Middleware (`main.py`):** Strips accidental leading `=` or stringified JSON wrappers emitted by n8n HTTP expressions (`sanitize_n8n_json_body`).

### 3.3 Dual-Database & Evidence Architecture (`collections.py`, `indexes.py`, `neo4j_connection.py`)
- **MongoDB (`meditra`):** 26+ collections with idempotent startup indexing (`safe_create_index` automatically resolves index spec conflicts). Includes partial unique indexes on `users.patient_slug` and `patient_profiles.patient_slug`, text/compound indexes on `pharmacy_catalog`, unique `analysis_id`/`reconciliation_id`/`evidence_id` indexes, and fail-closed `clinical_access_audit` & `interaction_audit_logs`.
- **Neo4j Dual-Layer Topology:**
  - **Shared Concept Layer (0 `owner_user_id` properties):** `(:Disease {system:'ICD-11', code})`, `(:Medicine {system:'RxNorm', code})`, `(:Food {name})`, `(:Interaction)`, `(:InteractionEvidence)`, `(:EvidenceSource)`.
  - **Tenant-Scoped Clinical Layer (`owner_user_id` mandatory):** `(:Patient)`, `(:MedicalReport)`, `(:MedicationExposure)`, `(:PatientInteractionAnalysis)`.
  - **Graceful Degradation:** When `driver` is `None` or offline, queries fall back seamlessly to MongoDB (`source: "neo4j_unavailable"`).

---

## 4. Technology Stack & Verified Package Versions
- **Frontend (`frontend/package.json`):** React `^18.2.0`, TypeScript `^5.3.3`, Vite `^5.0.12`, Tailwind CSS `^3.4.1`, `@react-three/fiber` `^8.18.0`, `@react-three/drei` `^9.122.0`, `three` `^0.160.1`, `@tanstack/react-query` `^5.17.19`, `recharts` `^2.12.2`, `framer-motion` `^11.0.3`, `firebase` `^10.7.2`, `react-markdown` `^10.1.0`, `remark-gfm` `^4.0.1`, `zod` `^3.22.4`.
- **Backend & ML (`Python 3.13.14` in `.venv`):** FastAPI (`>=0.109.2`), Uvicorn (`>=0.27.1`), Motor (`>=3.3.2`), PyMongo (`>=4.6.1`), Pydantic v2 (`>=2.6.1`), `firebase-admin` (`>=6.5.0`), `transformers` `5.16.1`, `torch`, `scikit-learn`, `joblib`, `pytesseract`, `paddleocr`, `pymupdf` (`fitz`), `google-generativeai` (`gemini-2.5-flash`), `neo4j`, `pytest` `9.1.1`.
- *(Conflict note: `backend/requirements.txt` only lists 11 minimal web/DB packages, omitting ML/OCR/Neo4j/Gemini dependencies present in `.venv`; see `18_Missing_Information_and_Conflicts.md`.)*

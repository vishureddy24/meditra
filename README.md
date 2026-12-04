# MediTra AI — Evidence-First Clinical Intelligence Platform

MediTra AI is a full-stack healthcare intelligence and medication safety platform that converts medical reports, discharge summaries, and prescriptions into structured clinical entities, verified drug–drug / drug–food / drug–disease safety evaluations, and patient-scoped interactive dashboards.

---

## Monorepo Structure

```text
mediTra/
├── frontend/               # React + TypeScript + Vite + Tailwind clinical SaaS UI
├── backend/                # FastAPI async backend (auth, OCR pipeline, safety engine, pharmacy, dashboards)
├── ml/                     # Fine-tuned Bio_ClinicalBERT Disease NER scripts, evaluation & FastAPI endpoint
├── doc_analysis_service/   # Document layout extraction (DocLayNet / Crop helpers) & storage utilities
├── automation/n8n/         # n8n automation workflow definitions
├── n8n/                    # Numbered Workflows 1–6 (OCR -> NER -> Standardization -> Neo4j -> Persistence -> Safety)
├── scripts/ops/            # Operational tooling (Indian medicine catalog seeder, DB/workflow sync diagnostics)
├── docs/                   # Architecture diagrams, OCR/NER audit reports, and reference documentation
├── .env.example            # Root environment variable template (placeholders only)
└── pytest.ini              # Monorepo test runner configuration
```

---

## Architecture Highlights

1. **Sequential Clinical Report Pipeline (Workflows 1–6):**
   * **OCR & Layout Parsing:** Extracts clean text, demographics, vitals, and lab panels from PDF/image uploads.
   * **Disease NER (`ml/`):** Fine-tuned `Bio_ClinicalBERT` with post-NER clinical hygiene filtering, assertion scoping (`PRESENT`/`ABSENT`/`POSSIBLE`), and symptom/procedure separation.
   * **Clinical Standardization:** Maps findings and medications to **ICD-10 / ICD-11**, **RxNorm**, and **LOINC** codes.
   * **Medication Reconciliation & Safety Engine:** Deterministic pairwise DDI (**DrugBank 6.0** + NLP mechanism classifier), DFI, and CTD drug–disease contraindication evaluation (including **AERD / Samter's Triad** risk stratification).
   * **Dual Persistence & Knowledge Graph:** Multi-tenant **MongoDB** collections + **Neo4j** 2-hop provenance graph (`Patient -> Disease / Medication -> Interaction -> EvidenceSource`).
2. **Patient & Clinical Surfaces (`frontend/`):**
   * Real-time per-user **Health Dashboard**, **Interactive Lab Mechanism Visualizer** (cardiac biomarkers, vitals, hematology, metabolic panels), **Knowledge Graph Explorer**, and **Report History**.
   * **Evidence-First AI Clinical Assistant:** Supports direct record lookups, full 7-part medication safety verification, and conversational Gemini + RAG clinical Q&A.
   * **Indian Retail Pharmacy Store (`253,973` SKUs):** Salt-level reconciliation, discontinued formulation blocking, and dispensing verification.
   * **LinkedIn-Style Hospital Sharing (`/p/:patientSlug`):** Consent-gated, role-restricted clinical view for verified hospital management and clinicians.

---

## Quick Local Setup

### 1. Environment Configuration
Copy `.env.example` values (with your real credentials) into:
* `backend/.env`
* `frontend/.env`
* `doc_analysis_service/.env`

Place your Firebase Admin SDK JSON at `backend/firebase-service-account.json` (ignored by Git). See `ml/README.md` to restore large Bio_ClinicalBERT weight binaries (`*.safetensors` / `*.bin`).

### 2. Backend (`:8080`)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
Set-Location backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8080
```

### 3. Frontend (`:5173`)
```powershell
Set-Location frontend
npm install
npm run dev -- --port 5173
```

### 4. Automated Verification
```powershell
# Backend test suite
.\.venv\Scripts\python.exe -m pytest backend\tests -v

# Frontend TypeScript check & production build
Set-Location frontend
npx tsc --noEmit
npm run build
```

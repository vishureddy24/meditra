# 05 — Complete End-to-End Methodology

MediTra AI operates across **four primary runtime pipelines**: (1) **Asynchronous Document Ingestion -> Knowledge Graph -> Clinical Screening (Workflows 1–6)**, (2) **Deterministic & Evidence-Grounded Medication Safety Screening**, (3) **Two-Mode AI Clinical Assistant Chatbot**, and (4) **3D Clinical Pharmacy Dispensing & Hospital Profile Sharing**.

---

## Pipeline A: Multi-Workflow Medical Report Processing (n8n Workflows 1–6)

```mermaid
flowchart LR
    S0["Upload\nPOST /api/v1/reports/upload"] --> W1A["WF1: Validate &\nPDF-to-PNG (300 DPI)"]
    W1A --> W1B["WF1: DocLayNet Detect +\nGap Recovery + Crop (:8001)"]
    W1B --> W1C["WF1: PaddleOCR-VL / Tesseract\nPSM 4/3 + Lexical Cleaning"]
    W1C --> W2["WF2: Bio_ClinicalBERT NER\n(80w Chunking + NegEx)"]
    W2 --> W3["WF3: ICD-11 / RxNorm / LOINC\n+ Candidate Validator"]
    W3 --> W4["WF4: Dual-Layer Neo4j MERGE\n(Tenant + Concept Nodes)"]
    W4 --> W5["WF5: Persist Report +\nReconcile 6 Med Statuses"]
    W5 --> W6["WF6: Fail-Closed Screening\n-> PatientInteractionAnalysis"]
```

### Stage A1 — Upload & Asynchronous Dispatch (`report_routes.py`, `processing_service.py`)
- **Purpose:** Accept patient medical PDF/images safely and trigger asynchronous workflow processing.
- **Inputs:** Multipart file upload (PDF/JPEG/PNG/TIFF/BMP, max 20 MB per `settings.py`; validated magic bytes via `file_validator.py`).
- **Processing & Storage:** Saved to `backend/uploads/` as `reports_<file_id>_original_file`; metadata document created in MongoDB `reports` (`status: "uploaded"` -> `"processing"`).
- **Handoff & Security:** `schedule_report_processing()` forwards file + `patient_id` + `report_id` + in-memory `Authorization` header (never persisted or logged) to n8n Webhook `http://localhost:5678/webhook/medical-report-processing` (`timeout=180s`).

### Stage A2 — PDF Rasterization & Layout Detection (`pipeline_routes.py`, `crop_service/main.py`)
- **PDF-to-PNG Cascade (`/pdf-to-png`):** Decodes base64 or disk upload and renders each page at **300 DPI** via `PyMuPDF (fitz)` -> fallback `pypdfium2` -> fallback `pdf2image` -> 1×1 blank guard.
- **DocLayNet Detection (`/doclaynet-detect`):** Runs HuggingFace object detection (`Aryn/deformable-detr-DocLayNet`) sorted top-to-bottom / left-to-right, classifies headings into 10 clinical bands (`_classify_heading`), recovers footer/disclaimers and **uncovered Header/Band/Column gaps** (added 2026-12-03 so multi-column labs like *Cardiac Biomarkers* and *Blood Group* headers are never dropped), merges consecutive matching sections, and adds `[8px x, 12px y]` padding.
- **Region Cropping (`crop_service/main.py` `:8001`, `POST /crop-regions`):** Parses multi-page image dictionaries, applies `[8px, 12px]` boundary padding, returns base64 PNG crops.

### Stage A3 — Dual OCR Extraction & Text Cleaning (`paddleocr_vl_service.py`, `POST /ocr-paddle`)
- **Primary / Configured Engine:** Configurable via `OCR_ENGINE` (`tesseract` fast default on Windows CPU; or lazy singleton `PaddleOCRVL(pipeline_version="v1.6", use_queues=False)` with MKLDNN/PIR disabled for Windows compatibility and transparent fallback to Tesseract).
- **Tesseract Optimization & Cleaning:** Resizes only low-res crops (`scale=1.0` for >=300px crops to prevent stroke distortion), uses `--psm 4` for multi-column tables (`Examination`, `Laboratory Results`, `Patient Information`, `Prescription`) with `--psm 3` fallback, filters `memati`-style garbage artifacts, normalizes common lexical OCR glitches (`LOL/WoL -> LDL`, `Hypertipidemia -> Hyperlipidemia`, `Troponin | -> Troponin I`).
- **n8n Reassembly (`Medical Report Processing Agent.json`):** Validates confidence threshold (0.85 gate), preserves multi-page provenance (`page: 1..N`), strips test disclaimers from clinical findings, and saves `clean_text`/`raw_text` to MongoDB.

### Stage A4 — Disease NER, Assertion Detection & Hygiene (`disease_ner_service.py`, Workflow 2)
- **Deduplication:** `_deduplicate_ocr_lines()` strips overlapping bounding-box duplicates before inference.
- **Inference:** `extract_diseases()` slices text into sliding word chunks (`max_words_per_chunk=80`, `word_overlap=20`), runs fine-tuned `Bio_ClinicalBERT` (`BertForTokenClassification`, 3 BIO labels), reconstructs spans using exact character offsets `text[start:end]`, and assigns confidence as `min(token_probs)`.
- **Clinical Post-Processing & NegEx Scoping:** `detect_clinical_assertion()` classifies bounded sentence clauses (`PRESENT`, `NEGATED`, `POSSIBLE`, `HISTORICAL`, `FAMILY_HISTORY`). Symptoms (`weakness`, `chest pain`, `nausea`, `dizziness`, `shortness of breath`) map to `SYMPTOM`; interventions (`PCI`, `ECG`) map to `PROCEDURE`; conjunction/anatomy/subword noise (`di`, `and jaw`) are rejected; diagnostic headers/codes (`I21.19`, `inferior wall STEMI`) canonicalize cleanly.

### Stage A5 — Multi-Terminology Standardization (Workflow 3, `standardization_service.py`)
- Routes `DISEASE` -> **WHO ICD-11 2026-01 MMS API** (OAuth 2.0 token cached), `MEDICINE` -> **NLM RxNav REST API** (`rxcui.json` exact + `approximateTerm.json` approx + ambiguity check), `LAB_TEST` -> **Local LOINC 2.82 Dictionary** + **Regenstrief Search API** (Basic Auth).
- **Plausibility Gate (`validate_candidate_match`):** Rejects zero-overlap/fragment candidates (`short` -> `LD27.6Z` marked `"rejected"`). Saves standardized entities + preserved `assertion` into `standardized_medical_entities`.

### Stage A6 — Knowledge Graph & Final Persistence (Workflows 4 & 5)
- **Graph Sync (`neo4j_connection.py`):** Resolves authentic `owner_user_id` from MongoDB report document (rejects `n8n_pipeline_agent`), `MERGE`s tenant-scoped `Patient`/`MedicalReport` nodes separately from shared `Disease`/`Medicine`/`Symptom` concept nodes, segregates `NEGATED`/`POSSIBLE` via `DOCUMENTS` edges without asserting active disease edges, and marks low-confidence/unmapped items `needs_review: true`.
- **Workflow 5 (`/persist-report`) -> Workflow 6 Trigger:** Atomically stamps report `status="processed"`, triggers `reconcile_patient_medications()` producing a deterministic `reconciliation_id`, and dispatches Workflow 6 asynchronously (`processing_service.py`).

---

## Pipeline B: Medication Reconciliation & Safety Analysis (Phase 4–6)

1. **6-Status Longitudinal Reconciliation (`medication_reconciliation_service.py`):** Aggregates `standardized_medical_entities`, `medical_entities`, and regex treatment-plan extraction into `CURRENTLY_PRESCRIBED`, `PATIENT_REPORTED`, `HISTORICAL`, `DISCONTINUED`, `PROPOSED`, `UNCERTAIN`, excluding lab biomarkers (`Troponin I`, `CK-MB`, `HbA1c`) and storing snapshots in `medication_reconciliation_history`.
2. **Screening Active Exposure Scope:** `run_patient_clinical_interaction_analysis()` screens ONLY `CURRENTLY_PRESCRIBED` and `PATIENT_REPORTED` (never generating false alarms from `HISTORICAL` or `DISCONTINUED` drugs), plus optional `PROPOSED` prospective candidates in memory (`auto_persist=False`).
3. **Triple-Layer Interaction & Evidence Grounding (`safety_engine.py`, `evidence_source_service.py`):**
   - **DDI:** Normalizes drug aliases & expands combination pills (`COMBINATION_DRUGS`), queries SQLite `ddi_interactions` (`191,135` pairs), optionally runs TF-IDF+LogReg classifier for mechanism phrasing, and applies `REVIEWED_INGREDIENT_PAIR_SEVERITY` (e.g., `acetylsalicylic acid + warfarin` -> `major`, `acetylsalicylic acid + ticagrelor` DAPT -> `moderate`).
   - **DFI:** Queries SQLite `dfi_interactions` (`2,512` instructions across 1,423 drugs), gated by food-category keywords (grapefruit CYP3A4, vitamin K, alcohol, dairy/calcium, caffeine, etc.).
   - **Drug–Disease (CTD):** Evaluates confirmed `PRESENT` conditions against `ctd_evidence` (`948,153` rows), enforcing CTD taxonomy (`therapeutic`, `marker/mechanism`, vs. `inferred_gene_association`) and 4-tier Aspirin–Asthma/AERD rules.
   - **Secondary Literature (`pubmed_service.py`):** Queries live NCBI E-utilities & PMC BioC (thread-safe TTL cache, 3 req/s default or 10 req/s with API key, HTTP 429 exponential backoff), verifying PMIDs strictly support entity context.
4. **Fail-Closed Dual Persistence (`persistence.py`):** Computes snapshot-anchored SHA-256 `analysis_id`, verifies `evaluation_context == "AUTHENTICATED_PATIENT"`, appends immutable `$setOnInsert` + `$push verification_history` evidence records to MongoDB, and syncs `:PatientInteractionAnalysis` / `:MedicationExposure` to Neo4j.

---

## Pipeline C: Two-Mode Evidence-First AI Chatbot (`chat_service.py`, `patient_context_service.py`, `safety_layer.py`)

1. **Intent Classification (`classify_question_intent`):** Inspects user message deterministically:
   - **Direct Question Mode (`_is_direct_record_query`):** Queries about own medications, conditions, symptoms, labs/vitals/biomarkers, or profile/allergies without interaction/safety triggers -> `_build_direct_record_answer()` returns concise, verified bullet sections directly from clean MongoDB/Neo4j context (no 7-section dump, no unrelated RAG pills).
   - **Verification Mode (`needs_medication_safety=True`):** Triggers in-memory prospective safety screening -> **Gemini 2.5 Flash** (`_build_gemini_prompt`) + authoritative deterministic **7-part clinical response formatter** (`build_seven_part_clinical_response`), deduplicating citations by `(source_name, url, pubmed_id)` and collapsing `NOT_FOUND` pairs cleanly.
   - **General Medical Q&A (`is_general_query=True`):** Gemini 2.5 Flash + TF-cosine RAG (`rag_service.py`) concise 2–5 sentence explanation.
2. **Healthcare Safety Guard (`safety_layer.py`):** Always runs `inspect_question_safety()` + `enforce_healthcare_safety()`: prepends **911 emergency warning** on red-flag chest pain/dyspnea/syncope/stroke terms, blocks self-directed dosage modifications, and guarantees the **mandatory non-diagnostic disclaimer**.

---

## Pipeline D: 3D Clinical Pharmacy Store & Consent-Gated Hospital Portal

1. **3D Pharmacy Catalog (`seed_indian_medicine_catalog.py`, `dispensing_service.py`, `PharmacyStorePage.tsx`):** Parses all `253,973` rows from Indian retail CSV (`is_discontinued` preserved; Rx/OTC classified by `OTC_SAFE_SALTS` + non-parenteral dosage forms), renders interactive Three.js 3D packaging boxes/bottles/blisters/inhalers + DailyMed SPL v2 4-view lightbox, verifies prescriptions deterministically (`Rules 0–4`), screens prospective DDIs, and persists orders in `pharmacy_orders` / `pharmacy_audit_logs`.
2. **Hospital Profile URL (`/p/:patientSlug`, `patient_share_routes.py`, `HospitalPatientRecordPage.tsx`):** Assigns unique LinkedIn-style handles (`<slug>-<4hex>`, customizable `3–48` chars), blocks unauthenticated/patient visitors (`HTTP 403`), enforces hospital approval consent workflows, and logs every access to `clinical_access_audit`.

# 06 — Complete Technical Implementation Details

MediTra AI comprises **16 major implemented software and AI/ML modules** across the Python FastAPI backend (`backend/`), ML workspace (`ml/`), React/TypeScript frontend (`frontend/`), n8n workflows (`n8n/`), and operational scripts (`scripts/ops/`). All modules are cross-linked via canonical Evidence IDs (`IMP-001`..`IMP-016` in `16_Evidence_Index.md` and `evidence/implementation/key_source_excerpts.md`).

---

## Module Summary & Implementation Status Matrix

| Module ID | Module Name | Primary Layer | Classification |
|---|---|---|---|
| **M-01** (`IMP-001`) | React 18 SaaS Frontend & Portal Routing | `frontend/src/` | **Implemented & Verified (`tsc` 0 errors)** |
| **M-02** (`IMP-002`) | FastAPI Core Gateway & Request Middleware | `backend/app/main.py` | **Implemented & Tested (Running `:8080`)** |
| **M-03** (`IMP-003`) | Multi-Factor Auth, Session, RBAC & Rate Limiting | `backend/app/api/auth/` | **Implemented & Tested** |
| **M-04** (`IMP-004`) | Document Upload, PDF Rasterization, DocLayNet & Crop Service (`:8001`) | `pipeline_routes.py`, `crop_service/` | **Implemented & Tested** |
| **M-05** (`IMP-005`) | Dual OCR Engine (`PaddleOCR-VL-1.6` + Tesseract PSM 4/3) | `paddleocr_vl_service.py` | **Implemented & Tested** |
| **M-06** (`IMP-006`) | `Bio_ClinicalBERT` Disease NER & NegEx Assertion Filtering | `disease_ner_service.py`, `ml_routes.py` | **Implemented & Tested** |
| **M-07** (`IMP-007`) | Multi-Terminology Standardization (ICD-11, RxNorm, LOINC 2.82) | `standardization_service.py`, `*_service.py` | **Implemented & Tested** |
| **M-08** (`IMP-008`) | Dual-Layer Neo4j Knowledge Graph & MongoDB Persistence | `neo4j_connection.py`, `collections.py` | **Implemented & Tested** *(Zero active Neo4j schema constraints noted in earlier audit vs Phase 5 Aura constraint verification; see `18`)* |
| **M-09** (`IMP-009`) | 6-Status Longitudinal Medication Reconciliation Engine | `medication_reconciliation_service.py` | **Implemented & Tested** |
| **M-10** (`IMP-010`) | Multi-Dimensional Medication Safety Engine (DDI, DFI, CTD) | `safety_engine.py`, `ddi/dfi/drug_disease` | **Implemented & Tested** *(26/29 base tests pass; 3 CTD comma-format legacy tests fail — see `08`)* |
| **M-11** (`IMP-011`) | 3-Tier Evidence Source Registry & NCBI PubMed/PMC BioC Client | `evidence_source_service.py`, `pubmed_service.py` | **Implemented & Tested** |
| **M-12** (`IMP-012`) | Asynchronous Multi-Agent n8n Orchestration (Workflows 1–6) | `n8n/*.json`, `processing_service.py` | **Implemented & Tested (via offline contracts & historical runs)** |
| **M-13** (`IMP-013`) | Two-Mode Evidence-First AI Chatbot & Healthcare Safety Layer | `chat_service.py`, `patient_context_service.py`, `rag_service.py`, `safety_layer.py` | **Implemented & Tested** |
| **M-14** (`IMP-014`) | Full Dashboard Synthesis, 2-Hop KG Explorer & Clinical Visualizers | `dashboard_service.py`, `components/explainer/`, `KnowledgeGraphExplorer.tsx` | **Implemented & Compilation-Verified** |
| **M-15** (`IMP-015`) | 3D Clinical Pharmacy Store & Automated Dispensing Engine (253,973 SKUs) | `dispensing_service.py`, `PharmacyStorePage.tsx`, `seed_indian_medicine_catalog.py` | **Implemented & Tested** |
| **M-16** (`IMP-016`) | LinkedIn-Style Patient Profile Handle (`/p/:patientSlug`) & Hospital Portal | `patient_share_routes.py`, `HospitalPatientRecordPage.tsx` | **Implemented & Tested** |

*(Legacy/Deprecated Note: `doc_analysis_service/` on port `8000` is a **Deprecated / Replaced** early microservice superseded by `backend/app/api/routes/pipeline_routes.py` + `backend/crop_service/main.py` on port `8001`.)*

---

## Module-by-Module Technical Specifications

### M-01 — Frontend Presentation Layer (`IMP-001`)
- **Purpose:** Responsive patient, doctor, hospital, and admin workspaces with interactive clinical explainers, 3D pharmacy viewer, and accessible WCAG AA dual-theme UX.
- **Files:** `frontend/src/App.tsx`, `vite.config.ts`, `contexts/AuthContext.tsx`, `ThemeContext.tsx`, `services/apiClient.ts`, `pages/dashboard/*.tsx`, `pages/doctor/*.tsx`, `pages/admin/*.tsx`, `pages/hospital/HospitalPatientRecordPage.tsx`.
- **Key Features:** Sticky header with scroll progress, `Cmd/Ctrl+K` Global Search Modal, Print CSS (`@media print`), UTM tracker (`utmTracker.ts`), reduced-motion media queries, toast feedback, 1-click Copy button on chatbot replies (`ChatPage.tsx`).
- **Status & Evidence:** **Implemented & Build-Verified** (`npx tsc --noEmit` exit `0`, Vite build cleanly transforms 3,060+ modules; live Vite preview on `:5173`).

### M-02 & M-03 — FastAPI Gateway, Auth, RBAC & Consent (`IMP-002`, `IMP-003`)
- **Purpose:** Primary async API server enforcing authentication, role-based access control, rate limiting, and audit logging.
- **Files & Classes:** `backend/app/main.py` (`lifespan`, `create_app`, `sanitize_n8n_json_body`), `backend/app/api/auth/middleware.py` (`get_current_user`, `check_rate_limit`, `require_admin`, `require_patient`, `require_verified_doctor`, `require_verified_hospital_personnel`, `require_clinical_report_access`), `auth_routes.py`, `admin_routes.py`, `doctor_routes.py`, `access_routes.py`, `consent_routes.py`.
- **Security:** `session_token` HttpOnly cookies + HS256 `admin_session` + Firebase Admin ID token verification; MongoDB `rate_limits` collection sliding window; SHA-256 token hashing; MFA step-up timestamp check (`15 min` window); explicit grant bounds (`starts_at <= NOW < expires_at` & `revoked_at IS NULL`).

### M-04 & M-05 — Ingestion, DocLayNet, Cropper & Dual OCR (`IMP-004`, `IMP-005`)
- **Purpose:** Convert PDFs/images into clean, section-aligned clinical text without truncating multi-page documents or multi-column lab tables.
- **Endpoints:** `POST /api/v1/reports/upload`, `POST /api/v1/process-report/{id}`, `POST /api/v1/pdf-to-png`, `POST /api/v1/doclaynet-detect`, `POST /crop-regions` (`:8001`), `POST /api/v1/ocr-paddle`, `POST /api/v1/report/{id}/retry`.
- **Algorithms:** 300 DPI raster cascade (`PyMuPDF -> pypdfium2 -> pdf2image`); `Aryn/deformable-detr-DocLayNet` region classification across 10 sections (`_classify_heading`) + footer recovery + Header/Band/Column gap recovery; `[8px, 12px]` boundary padding; dual OCR routing (`PaddleOCRVL v1.6` with MKLDNN disabled or `Tesseract --psm 4` / `--psm 3` fallback, `scale=1.0` for crops >=300px, lexical noise cleaning `LOL->LDL`, `Troponin |->Troponin I`).

### M-06 — Fine-Tuned `Bio_ClinicalBERT` Disease NER & Clinical Hygiene (`IMP-006`)
- **Files & Functions:** `backend/app/services/disease_ner_service.py` (`load_ner_model`, `extract_diseases`, `_deduplicate_ocr_lines`, `detect_clinical_assertion`, `normalize_and_classify`), `backend/app/api/routes/ml_routes.py` (`POST /api/ml/extract-diseases`, `GET /api/ml/health`).
- **Processing Logic:** Offline HF load of `<repo>/ml/medical_ner_final`; deduplicates repeated OCR lines; slides 80-word chunks (`overlap=20`, max BERT tokens `512`); aggregates `B-DISEASE`/`I-DISEASE` character offsets; scores span confidence via `min(token_probs)`; classifies bounded sentence assertions (`PRESENT`, `NEGATED`, `POSSIBLE`, `HISTORICAL`, `FAMILY_HISTORY`); drops subword/conjunction/anatomical fragments (`di`, `and jaw`, `left arm`); reclassifies symptoms (`CLINICAL_SYMPTOMS` -> `SYMPTOM`) and interventions (`CLINICAL_PROCEDURES` like `PCI` -> `PROCEDURE`); canonicalizes diagnoses & ICD-10 hints (`I21.19`, `inferior wall STEMI` -> `Acute Inferior Wall Myocardial Infarction (STEMI)`).

### M-07 — Multi-Terminology Standardization (`IMP-007`)
- **Files & Endpoints:** `standardization_service.py` (`standardize_single_entity`, `validate_candidate_match`, `save_standardized_entities_to_db`), `icd11_service.py`, `rxnorm_service.py`, `loinc_service.py`, `standardization_routes.py` (`POST /api/v1/standardization`, `/standardize/batch`).
- **Integration:** WHO ICD-11 OAuth2 token-cached REST API (`2026-01` MMS linearization); NLM RxNorm exact (`rxcui.json`) + approximate (`approximateTerm.json`) lookup; Local LOINC 2.82 common panel lookup + Regenstrief Search API; candidate plausibility filter (`matched`, `ambiguous`, `not_found`, `rejected`, `not_applicable`) saving to `standardized_medical_entities`.

### M-08 — Knowledge Graph & Dual-Database Persistence (`IMP-008`)
- **Files:** `backend/app/database/collections.py` (26+ collections), `indexes.py` (`safe_create_index`), `neo4j_connection.py` (`get_patient_graph_context`, `save_patient_graph_nodes`, `sync_medication_exposures_to_graph`, `sync_patient_interaction_analysis_to_graph`, `get_patient_interaction_graph_provenance`), `pipeline_routes.py` (`/graph-construction`, `/persist-report`).
- **Invariants:** Tenant nodes (`Patient`, `MedicalReport`, `MedicationExposure`, `PatientInteractionAnalysis`) always scoped by `owner_user_id`; shared biomedical concepts (`Disease`, `Medicine`, `Food`, `Interaction`, `InteractionEvidence`, `EvidenceSource`) contain 0 `owner_user_id` properties; `NEGATED`/`POSSIBLE` assertions attach via `DOCUMENTS` edges only; legacy service identity `'n8n_pipeline_agent'` rejected fail-closed.

### M-09, M-10 & M-11 — Reconciliation, Medication Safety Engine & Evidence Grounding (`IMP-009`..`IMP-011`)
- **Files:** `medication_reconciliation_service.py` (`reconcile_patient_medications`, `extract_medication_mentions_from_text`), `medication_safety/safety_engine.py` (`MedicationSafetyEngine`), `ddi_service.py`, `dfi_service.py`, `drug_disease_service.py`, `normalization.py`, `evidence_source_service.py` (`validate_ddi_evidence`, `validate_dfi_evidence`, `validate_ctd_drug_disease_evidence`, `SOURCE_REGISTRY`), `pubmed_service.py` (`PubMedService`), `persistence.py` (`is_production_eligible_analysis`, `persist_analysis_to_mongo`), `medication_safety_routes.py`.
- **Logic:** 6-status reconciliation excludes lab biomarkers (`is_lab_biomarker`) & treatment-plan suffix noise; O(1) SQLite lookups across 191,135 DDI pairs + 2,512 DFI rows + 948,153 CTD rows; auxiliary TF-IDF + Logistic Regression phrasing classifier; combination pill expansion (`Augmentin`, `Percocet`); DAPT `acetylsalicylic acid + ticagrelor` aligned to `moderate` bleeding precaution while `acetylsalicylic acid + warfarin` is `major`; CTD inferred gene links strictly isolated from contraindications; NCBI E-utilities & BioC rate-limited (3–10 req/s) + 86,400s TTL cache; immutable `$setOnInsert` evidence versioning in `interaction_evidence`.

### M-12 — Multi-Workflow n8n Orchestration (`IMP-012`)
- **Files:** `n8n/Medical Report Processing Agent.json` (33 nodes), `workflow_2_medical_entity_extraction.json` (9 nodes), `workflow_3_medical_entity_standardization.json` (8 nodes), `workflow_4_patient_knowledge_graph.json` (9 nodes), `workflow_5_final_persistence.json` (8 nodes), `workflow_6_clinical_interaction_analysis.json` (11 nodes), `processing_service.py` (`schedule_report_processing`, `dispatch_workflow_6_clinical_interaction_screening`).
- **Resilience:** Bypassed deadlocked `Merge` node in WF1; propagated `owner_user_id` strictly across WF3–WF6 rejecting placeholder IDs; graceful degradation (`n8n_unreachable`) if n8n container is offline.

### M-13 — Evidence-First Two-Mode AI Chatbot & Safety Layer (`IMP-013`)
- **Files:** `patient_context_service.py` (`classify_question_intent`, `get_patient_relevant_context`, `_extract_profile_from_report_text`, `_extract_lab_and_vital_lines`), `chat_service.py` (`process_patient_chat_message`, `_is_direct_record_query`, `_build_direct_record_answer`, `build_seven_part_clinical_response`), `rag_service.py` (5-doc medical TF-cosine KB), `gemini_service.py` (`gemini-2.5-flash` with 429 retry), `safety_layer.py`, `chat_routes.py`.
- **Routing:** Direct Question Mode cleanly renders only requested sections (`Active Medications`, `Verified Medical Conditions`, `Reported Symptoms`, `Recent Lab Values`, `Patient Profile & Allergies`) without RAG pill clutter; Verification Mode triggers deterministic 7-part clinical reports with structured `evidence_cards`, deduplicated `citations`, collapsed `NOT_FOUND` disclosure, and `enforce_healthcare_safety()` emergency/dosage/disclaimer guards.

### M-14 — Clinical Dashboard, 2-Hop KG Explorer & Visualizers (`IMP-014`)
- **Files:** `dashboard_service.py` (`get_full_dashboard_data`), `dashboard_routes.py` (`GET /api/v1/dashboard/full`, `/knowledge-graph`), `ClinicalMechanismExplainer.tsx` (4 organ cascades: Coagulation, AERD Airway, Hepatic CYP3A4, Renal Hemodynamics), `InteractiveLabVisualizer.tsx` (Cellular CBC & Thoracic hemodynamics), `KnowledgeGraphExplorer.tsx` (radial 2-hop graph + PMID inspector), `ReportHistory.tsx` (Reconciled Meds tab, 0-byte badging, Print export).

### M-15 — 3D Clinical Pharmacy Store & Dispensing Engine (`IMP-015`)
- **Files:** `scripts/ops/seed_indian_medicine_catalog.py` (253,973 rows idempotently seeded into `pharmacy_catalog`), `dispensing_service.py` (Rules 0–4), `dailymed_media_service.py`, `pharmacy_routes.py`, `PharmacyStorePage.tsx`, `Medicine3DViewer.tsx`, `Medicine3DModel.tsx`, `medicineTextureGenerator.ts`, `MedicationGalleryModal.tsx`.
- **Capabilities:** Parametric Three.js 3D packaging models (`tablet_box`, `capsule_bottle`, `blister_strip`, `inhaler`) with procedural Canvas2D textures; live catalog search over all 253,973 SKUs (7,905 discontinued items visibly badged & auto-rejected); automated Rx salt matching against active reports + prospective DDI safety gate.

### M-16 — LinkedIn-Style Patient Handle (`/p/:patientSlug`) & Hospital Access Portal (`IMP-016`)
- **Files:** `patient_share_routes.py`, `user_service.py` (`generate_unique_patient_slug`, `validate_custom_patient_slug`, `backfill_patient_slugs`), `HospitalPatientRecordPage.tsx`, `SettingsPage.tsx`.
- **Capabilities:** Auto-generates unique `<slug>-<4hex>` handle per patient + user-editable LinkedIn handle (`PATCH /api/v1/patient/share-slug`); restricts `GET /api/v1/hospital/patients/{patient_slug}` strictly to verified `hospital_admin`/`hospital_management`/`clinician` roles; enforces patient consent (`pending` / `approved` / `declined` / `revoked`) and writes immutable access records to `clinical_access_audit`.

# 12 — Limitations and Future Scope

---

## 1. Current Technical, Model, Dataset & Evaluation Limitations

### A. AI / ML Model Limitations
1. **Disease-Only Bio_ClinicalBERT Labels (`MOD-001`):** Fine-tuned strictly on 3 BIO labels (`O`, `B-DISEASE`, `I-DISEASE`) using scientific PubMed abstracts (NCBI Disease Corpus). Medication, symptom, lab-test, dosage, and procedure extraction rely on deterministic regex rules (`CLINICAL_SYMPTOMS`, `PHARMACEUTICAL_ALLOWLIST`, `_LAB_AND_VITAL_PATTERNS`) rather than a multi-label clinical transformer trained on inpatient discharge notes (e.g., i2b2/n2c2).
2. **Exact-Span Precision Ceiling (`70.16%` Precision, `77.51%` Test F1):** Bio_ClinicalBERT occasionally splits long modifier phrases or flags non-disease clinical nouns (`and jaw`, `PCI`, `di`) when transferred to emergency reports, requiring heuristic post-NER filtering (`disease_ner_service.py`).
3. **NegEx & Assertion Regex Scope:** `detect_clinical_assertion()` relies on bounded clause regex triggers (`NEGATION_TRIGGERS`, `POSSIBLE_TRIGGERS`), which can misclassify complex double-negations or multi-sentence syntactic dependencies.
4. **DDI Classifier Generalization Ceiling (`MOD-002`):** As proven by `audit_ddi_classifier.py`, `191,135` DrugBank pairs collapse to 90 phrasing templates; held-out Template-Grouped F1 drops from `1.000` to `0.3681` Macro-F1 (`0.6989` accuracy). The classifier categorizes prose phrasing rather than predicting biological interactions from SMILES/molecular graphs.
5. **Minimal Local RAG Corpus (`rag_service.py`):** The standalone knowledge retriever uses a static Python term-frequency index over just **5 sample documents** (`Diabetes`, `Hypertension`, `CKD`, `Rheumatoid Arthritis`, `Appendicitis`) without dense embeddings or vector DB indexing.

### B. OCR & Layout Processing Limitations
1. **Low-DPI Sensitivity:** While native 300 DPI PDFs reach `0.00%` CER/WER on benchmark `TEST-RPT-001`, low-resolution screenshots (`~72 DPI`) retain `24.39%` CER / `29.67%` WER (`RES-003`).
2. **DocLayNet Multi-Column Coverage Dependence:** Stylish multi-column images (e.g., Apollo STEMI `#ed9b3891`) required adding uncovered Header/Band/Column gap recovery sweeps in `pipeline_routes.py` (`2026-12-03`). Newly added gap recovery logic has unit tests on the OCR route (`5/5` passed) but awaits fresh n8n-triggered multi-column PDF end-to-end execution.
3. **Uncalibrated VLM Scores & CPU Cold Start:** `PaddleOCR-VL-1.6` takes ~10–12s cold initialization on Windows CPU and assigns `calibrated=False` (`0.50`) when markdown lacks layout boxes; hence `settings.py` defaults to `"tesseract"`.

### C. Known Bugs, Regression & Integration Debt
1. **CTD Comma-Format Regression (`3 Failed Tests` on `2026-12-03`):** Updating `normalize_disease_name()` stripped commas (`"Diabetes Mellitus, Type 2"` -> `"diabetes mellitus type 2"`), causing SQLite exact/LIKE lookups against comma-preserved `"diabetes mellitus, type 2"` / `"acidosis, lactic"` in `ctd_evidence` to miss (`test_medication_safety_and_chatbot.py` 3/29 failed).
2. **Incomplete Live Clinical Submodules:**
   - `dailymed_service.py` stub (`fetch_drug_information` returning `{}`) was noted in earlier audits, while rich DailyMed v2 label-image lookup now lives separately inside `pharmacy/dailymed_media_service.py` (`Conflict / Cleanup Needed`).
   - openFDA API (`OPENFDA`) is registered in `SOURCE_REGISTRY` metadata but has no live clinical endpoint query implementation.
   - `medical_analysis_service.py` `gemini_analysis()` / `openai_analysis()` delegate to deterministic `rule_based_analysis()`.
   - `medicine_reminders` collection and dashboard reminder checkboxes lack a background notification worker (email/SMS push cron).
   - `data/full/` (**MedMentions corpus**) sits unused in the repo.
   - `backend/requirements.txt` omits ML/OCR/Neo4j/Gemini dependencies (only lists 11 minimal web/DB packages).
3. **Unexecuted Full Post-Reorg Regression:** After the monorepo reorganization and Nov 27–Dec 3 updates (`pharmacy`, `/p/:patientSlug`, Apollo hygiene/OCR), 57 targeted tests were executed today (`54 passed, 3 failed`), leaving ~152 older tests (`Phase 4–9` suites, last passed `186/186` on `2026-11-26`) not re-run in a single post-edit full run.

### D. Clinical Validation, Security & Scalability Limitations
- **Zero Clinical Validation:** Tested exclusively on synthetic reports (`TEST-RPT-001`, `TEST-RPT-002`, fictional Apollo `AH-2026-11873`) and curated public datasets. No physician double-blind trial, ethics-board approval, or hospital EHR HL7/FHIR integration exists.
- **Database Scale & Indexing Constraints:** Large CSV `data/dataset/CTD_chemicals_diseases.csv` (`913 MB`, `9.83M` rows) is pre-indexed offline into local SQLite (`310 MB`), which scales well single-node but would require PostgreSQL/FTS or Neo4j centralization for multi-worker cloud deployment.
- **Transient Dev Proxy Errors:** When FastAPI `:8080` restarts while Vite `:5173` serves cached UI, `/api/v1/auth/me` briefly returns proxy `500` until Uvicorn binds `:8080`.

---

## 2. Roadmap & Concrete Future Scope (Consistent with Current State)
1. **Immediate Regression Fix:** Normalize/preserve MeSH comma variants in SQLite `ctd_evidence` queries (`lookup_ctd_disease`) and run all `209` collected tests (`pytest backend/tests/`).
2. **Multi-Class Clinical NER Upgrade:** Fine-tune Bio_ClinicalBERT (or PubMedBERT) on **MedMentions** (`data/full/` already present) or n2c2 clinical corpus so medications, dosages, symptoms, lab analytes, and procedures are predicted via deep NLP rather than regex allowlists.
3. **Dense Hybrid RAG Index:** Replace the 5-doc TF-cosine corpus in `rag_service.py` with indexed PubMed/DailyMed/guideline vector embeddings (e.g., Qdrant/pgvector or Atlas Vector Search).
4. **Molecular Graph DDI Prediction (`Optional Research Extension`):** Pair DrugBank lookup with molecular structure GNNs / ChemBERTa embeddings to predict unrecorded candidate interactions on unseen drugs while still preserving `NOT_FOUND` provenance distinction.
5. **HL7 FHIR R4 Export & Notification Workers:** Export standardized patient twins as FHIR `Bundle` (`Patient`, `Condition`, `MedicationStatement`, `Observation`, `Consent`) and deploy async reminder schedulers + Docker Compose manifests (`docker-compose.yml` for Frontend, FastAPI, Cropper, n8n, Neo4j).

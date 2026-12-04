# 13 — Individual Team Member Contributions

---

## 1. Strict Verification Disclosure (`CRITICAL CLARIFICATION REQUIRED`)
An exhaustive inspection of the repository, documentation (`docs/`, `frontend/`, `backend/`, `ml/`), and Antigravity artifacts (`presentation_deck.md`, `what_we_did_presentation.md`, phase audit reports) yielded the following exact findings:

1. **No Team Roster / Registration Numbers Found:**
   - `presentation_deck.md` contains unfilled template placeholders:
     ```markdown
     **Presenter**: Student Name (Reg No: XXXXXXXX)
     **Department**: Department of Computer Science & Engineering
     **Guide / Supervisor**: Dr. / Prof. Supervisor Name
     ```
   - No `CONTRIBUTORS.md`, academic synopsis PDF, project diary, or task-allocation spreadsheet exists in the workspace.
2. **Git Commit History Unavailable for Attribution:**
   - Running `git log` returned `fatal: your current branch 'master' does not have any commits yet` (local repository was initialized without committed history).
3. **Observed Synthetic Test Identifiers (Not Guaranteed to Represent All Team Members):**
   - Synthetic test reports contain `"N Viswa Vardhan Reddy"` (`TEST-RPT-001`) and `"Vishu Reddy"` (`TEST-RPT-002`); backend default admin email in `settings.py` reflects the workspace owner environment. However, university registration numbers, team size (solo vs. multi-member group), supervisor name, and module ownership assignments across teammates **CANNOT BE VERIFIED FROM REPOSITORY ARTIFACTS**.

---

## 2. Work Packages Requiring Student Confirmation Before Viva / Presentation
Because **Individual Contribution (5/30 Marks)** is evaluated during VIVA, please fill in the confirmed team member names, registration numbers, and module assignments using the complete list of implemented work packages verified in this repository:

| Work Package / Module Group | Implemented Technical Artifacts in Workspace | Primary Owner *(Confirm Member Name & Reg No)* |
|---|---|---|
| **WP-1: Document Ingestion, Layout & Dual OCR** | PDF-to-PNG cascade, `Aryn/deformable-detr-DocLayNet` + gap recovery, Crop service (`:8001`), PaddleOCR-VL / Tesseract PSM 4/3, OCR CER/WER benchmark (`evaluate_ocr_quality.py`) | **REQUIRES CONFIRMATION** |
| **WP-2: Bio_ClinicalBERT Disease NER & Post-Processing** | NCBI Disease PubTator preprocessing, Colab T4 fine-tuning (`NER_biobert.ipynb`), `ml/medical_ner_final/`, sliding-window inference, NegEx clinical assertions & Apollo STEMI hygiene (`disease_ner_service.py`) | **REQUIRES CONFIRMATION** |
| **WP-3: Multi-Terminology Standardization & Neo4j KG** | WHO ICD-11 OAuth2, NLM RxNorm, LOINC 2.82 local+API, candidate validation (`standardization_service.py`), Dual-layer Neo4j Cypher schema (`neo4j_connection.py`) & 6 n8n workflows (`n8n/*.json`) | **REQUIRES CONFIRMATION** |
| **WP-4: Medication Reconciliation, Safety Engine & Literature Evidence** | 6-status reconciler, SQLite DrugBank/DFI/CTD indexing (`1.14M` rows), TF-IDF+LogReg DDI classifier & anti-leakage audit (`audit_ddi_classifier.py`), 3-tier evidence taxonomy, NCBI PubMed/PMC BioC client | **REQUIRES CONFIRMATION** |
| **WP-5: Evidence-First Chatbot, RAG & Safety Layer** | Two-mode intent router, Gemini 2.5 Flash + RAG, 7-part clinical report builder, 4-tier Asthma/AERD stratification, Emergency/Dosage/Disclaimer guardrails (`chat_service.py`, `safety_layer.py`) | **REQUIRES CONFIRMATION** |
| **WP-6: Frontend UI, 3D Pharmacy Store & Hospital `/p/:patientSlug` Portal** | React 18 + TS SPA (`frontend/`), 39-item WCAG AA UX polish, 4-organ explainer, Three.js 3D packaging studio + 253,973 Indian SKU dispensing verification, LinkedIn-style hospital consent portal | **REQUIRES CONFIRMATION** |
| **WP-7: Security, Auth, Validation & Monorepo Integration** | Firebase + HttpOnly session + Admin OTP RBAC, fail-closed synthetic guards, immutable `$setOnInsert` evidence versioning, `209`-test pytest suite, workspace reorganization | **REQUIRES CONFIRMATION** |

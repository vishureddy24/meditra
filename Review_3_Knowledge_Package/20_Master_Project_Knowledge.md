# 20 — Master Project Knowledge Document (`MediTra AI`)

**Extraction Date:** December 3, 2026  
**Purpose:** Complete, self-contained technical, research, experimental, and architectural reference for **MediTra AI** supporting B.Tech Final-Year Review 3 (External Evaluation, 30-mark rubric). Detailed module files, raw logs, configs, and figures are cross-referenced via `01`–`19`, `evidence/`, and `assets/`.

---

## 1. Executive Summary & Official Identity
- **Official Platform Title:** **MediTra AI — Personalized Clinical Intelligence Platform & Digital Medical Twin** *(earlier Review 2 docs used "MediTra AI (MediVerse AI)" or "MediGraph AI")*.
- **Problem Addressed:** Medical reports remain trapped in fragmented PDFs/low-resolution scans; naive OCR corrupts lab tables (`LDL` -> `LOL`) and drops multi-column biomarkers; off-the-shelf NER confuses symptoms/procedures/negated findings with active diseases; uncalibrated ML DDI models memorize synthetic DrugBank sentence templates; and standard LLMs fabricate PubMed PMIDs or conflate `"no record found"` with `"clinically safe"`.
- **Core Solution:** A five-tier monorepo platform (`frontend/`, `backend/`, `ml/`, `n8n/`, `automation/`, `scripts/ops/`, `data/`) combining asynchronous **n8n multi-workflow orchestration (`Workflows 1–6`)**, **300 DPI + DocLayNet + uncovered-gap recovery + Dual OCR (`PaddleOCR-VL-1.6` / Tesseract PSM 4/3)**, fine-tuned **`Bio_ClinicalBERT` Disease NER** with **NegEx clinical assertions**, **WHO ICD-11 / NLM RxNorm / LOINC 2.82** ontology standardization, **Dual-Layer Neo4j + MongoDB Atlas persistence**, a deterministic **Medication Safety Engine** (`DrugBank 6.0`, `CTD`, `PubMed/PMC BioC`), a **Two-Mode AI Clinical Assistant (`Gemini 2.5 Flash` + Safety Layer)**, a **3D Clinical Pharmacy Store (`253,973` Indian retail SKUs)**, and a **consent-audited hospital-only `/p/:patientSlug` portal**.

---

## 2. Literature Foundation & Technical Novelty (`LIT-001`..`LIT-009`)
- **Pretrained & Clinical NLP Foundation:** `emilyalsentzer/Bio_ClinicalBERT` (`arXiv:1904.03323`, Continual Pretraining from `BioBERT` [`arXiv:1901.08746`] on ~880M MIMIC-III words) + NCBI Disease Corpus (`793` abstracts). *(Note: Full academic paper PDFs are not stored in the repository; local model card and database registry citations are verified directly.)*
- **Biomedical Knowledgebases & RCT Benchmarks:** `DrugBank 6.0` (Knox et al., *NAR* 2024, `10.1093/nar/gkad976`), `CTD` (Davis et al., *NAR* 2023, `10.1093/nar/gkac833`), `openFDA` (Kass-Hout et al., *JAMIA* 2016), plus live NCBI EFetch clinical validation of **Aspirin + Warfarin** bleeding risk via **ARIES-HM3** RCT (Mehra et al., *JAMA* 2023, PMID `37950897`, `RR 0.66`, `P=0.002`), **PRAISE-HM3** ($n=3,365$, PMID `42863594`), and **DIOAC-GIB** (PMID `42927649`, Aspirin `OR=1.31`, Antiplatelets `OR=1.97`).
- **Four Core Technical & Epistemological Innovations:**
  1. **3-Axis Decoupled Evidence Validation (`evidence_source_service.py`):** Independently tracks `source_record_status`, `clinical_evidence_status`, and `patient_specific_validation_status` while separating `clinical_severity` (`major`, `moderate`, `minor`, `unknown`) from `evidence_quality` (`HIGH`, `MODERATE`, `LOW`, `INSUFFICIENT`).
  2. **Self-Audited Anti-Leakage DDI Governance (`audit_ddi_classifier.py`):** Empirically exposed 100% template overlap across 90 sentence frames in `db_drug_interactions.csv` and deliberately bounded the TF-IDF+LogReg model to phrasing categorization while keeping `O(1)` SQLite canonical lookup authoritative.
  3. **4-Tier Aspirin–Asthma Stratification & CTD Taxonomy Enforcement:** Separates ordinary asthma (~90–95% tolerance, `interaction_detected=False`) from confirmed **AERD / Samter's Triad** (`major`, `clinical_contraindication`), suspected sensitivity (`UNCERTAIN`), and historical reaction (`REVIEW_REQUIRED`); isolates `838,660` computational CTD gene overlaps (`88.45%` of indexed CTD) from direct contraindications.
  4. **Zero-Hallucination & Multi-Column Recovery Safeguards:** Blocks generic NAR overview articles (`PMID 29126136`) & unrelated citations (`PMID 12345678`), mandates *"NOT_FOUND ≠ safe"* disclosure, recovers uncovered two-column DocLayNet gaps (`Blood Group`, `Cardiac Biomarkers`), and blocks synthetic fixtures (`SYNTHETIC_FIXTURE`, `n8n_pipeline_agent`) fail-closed from production stores.

---

## 3. System Architecture & 16 Major Modules (`IMP-001`..`IMP-016`)
- **Ports & Stack (`2026-12-03` Verified Active Architecture):**
  - `frontend/` (`:5173`): React 18.2, TypeScript 5.3, Vite 5.0, Tailwind 3.4, Three.js / `@react-three/fiber` 8.18, React Query, Recharts. *(Clean `npx tsc --noEmit` exit `0`.)*
  - `backend/` (`:8080`): FastAPI + Uvicorn, Motor/PyMongo (MongoDB Atlas `meditra`, 26+ collections), Firebase Admin + HttpOnly session + Admin OTP RBAC, Bio_ClinicalBERT, TF-IDF DDI model, Gemini 2.5 Flash, SQLite `medication_safety.db`.
  - `backend/crop_service/` (`:8001`): Dedicated FastAPI image section cropper with `[8px, 12px]` boundary padding. *(Supersedes legacy `doc_analysis_service/` `:8000`.)*
  - `n8n/` (`:5678`): 6 workflows totaling 78 nodes (WF1 33, WF2 9, WF3 8, WF4 9, WF5 8, WF6 11).
  - `Neo4j` (`bolt://127.0.0.1:7687`): Dual-layer topology separating shared concept nodes (0 `owner_user_id` properties) from tenant-scoped `:Patient`, `:MedicalReport`, `:MedicationExposure`, `:PatientInteractionAnalysis` nodes, with automatic MongoDB fallback if Neo4j is offline.

---

## 4. Models & Datasets (`MOD-001`..`MOD-005`, `DAT-001`..`DAT-006`)
1. **`Bio_ClinicalBERT` Disease NER (`MOD-001`):** Fine-tuned on Colab T4 (`epochs=5`, `lr=2e-5`, `batch=16`, `max_len=128`, `fp16=True`, `seed=42`) on official **NCBI Disease Corpus (`DAT-001`: `593` train / `100` dev / `100` test, `184,550` tokens)**. Runtime adds 80-word sliding windows (`overlap=20`), NegEx assertions, symptom/procedure separation, and STEMI/ICD-10 rules.
2. **DDI Mechanism Classifier (`MOD-002`):** `TfidfVectorizer(12000, 1–2 ngrams)` + balanced `LogisticRegression(C=2.0)` over **8 mechanism classes** trained on **191,135 canonical DrugBank pairs (`DAT-002`: `133,794` train / `28,670` val / `28,671` test)**.
3. **DocLayNet + Dual OCR (`MOD-003`, `MOD-004`):** Pretrained `Aryn/deformable-detr-DocLayNet` + Header/Band/Column gap recovery + `PaddleOCR-VL-1.6` (0.9B VLM) / `Tesseract --psm 4` (`--psm 3` fallback).
4. **LLM & RAG (`MOD-005`):** `gemini-2.5-flash` + Python TF-cosine similarity over a 5-topic internal corpus (non-diagnostic fallback Q&A; all clinical safety findings are deterministic).
5. **Additional Datasets:** DFI JSON (`1,423` drugs / `2,512` statements, `DAT-003`); CTD CSV (`9,831,724` scanned -> `948,153` indexed rows, `DAT-004`); **Indian Retail Medicine CSV (`253,973` SKUs incl. `7,905` discontinued, seeded 100% into `pharmacy_catalog`, `DAT-005`)**; **LOINC 2.82 (`109,325` terms, `DAT-006`)**; plus unused archival **MedMentions (`data/full/`)**.

---

## 5. Complete Experimental Results, Testing & Inference (`RES-001`..`RES-006`, `TST-001`..`TST-007`)
- **Bio_ClinicalBERT NER (`RES-001`):** Dev Best F1 = **`0.7417`**; Held-Out Test: Precision **`0.7016`**, Recall **`0.8657`**, F1 **`0.7751`**, Token Accuracy **`0.9673`**. *Inference:* Recall-oriented clinical coverage (86.57%) with exact-span precision capped by modifier boundaries & biomedical-to-hospital domain shift, cleanly mitigated by post-NER symptom/procedure/fragment hygiene.
- **DDI Classifier Audit (`RES-002`):** Standard Split Test = `1.0000` Acc/F1 (`0.000085` Brier; vs Majority baseline `0.3207`, Stratified `0.2016`), Drug-Disjoint Split = `0.9998` Acc / `0.9990` Macro-F1, **Template-Grouped Split (`0%` leakage across 18 unseen templates)** = **`0.6989` Acc / `0.3681` Macro-F1 / `0.6718` Weighted-F1**. *Inference:* Proves `100%` template overlap and circular rule-labeling in DrugBank prose; validates relying on `O(1)` lookup over ML certainty.
- **OCR Audit (`RES-003`):** 72 DPI capture reduced CER `40.73% -> 24.39%` and WER `66.44% -> 29.67%` (`LOL`->`LDL`); 300 DPI Native PDF reached **`0.00%` CER / `0.00%` WER** (`1,734` chars / `247` words, **`12/12` quantitative fields** exact, `10/10` heading classes, `0.9541` avg OCR confidence on WF1 execution `#239`). Multi-column Apollo STEMI `#ed9b3891` uncovered DocLayNet gap omission -> resolved cleanly (`Troponin I 11.2ng/mL`, `CK-MB 52`, `BNP 210`, `LVEF 42%`, `B Positive`, `Subash Candra`, 4 meds, `RES-006`).
- **Standardization & PubMed Audits (`RES-004`, `RES-005`):** `10/10` live ICD-11/RxNorm/LOINC resolution + fragment rejection (`short`); Top-20 PubMed audit proved `1,718` keyword hits yield only `3/20 (15%)` direct concomitant evidence.
- **Pytest & Build Verification (`2026-12-03`):** `209` tests collected across `20` files; today's targeted runs passed `11/11` (`clinical_hygiene_and_chat_modes`), `5/5` (`pipeline_ocr_route`), `11/11` (`pharmacy_store`), `1/1` (`hospital_patient_sharing`), `npx tsc --noEmit` (`0` errors), and `26/29` (`medication_safety_and_chatbot` with **3 disclosed CTD comma-format failures**). Archival Phase 9 full regression passed `186/186` on `2026-11-26`.

---

## 6. Key Limitations, Missing Info & Team Confirmation Required
1. **Unverified Team Identity (`13_Individual_Contributions.md`):** Student names, registration numbers, guide name, and per-member module split are missing (`presentation_deck.md` has placeholders; Git has 0 commits).
2. **Known Regression Defect (`12`, `18`):** Fix comma stripping between `normalize_disease_name` and `ctd_evidence` (`3` failing tests) and run full `209`-test suite.
3. **Illustrative vs. Measured Chart Warning:** `fig_7_1_observed_outcomes.png` Panel (c) stage latencies (`9.64s`) and Panel (a) `66.7%` baseline bar are hardcoded illustrative visuals, NOT raw profiler outputs.
4. **Academic Boundary:** No multi-hospital IRB clinical trial, live push notification worker, or full-text PDF literature corpus is included in the workspace (`Limitations & Future Scope`).

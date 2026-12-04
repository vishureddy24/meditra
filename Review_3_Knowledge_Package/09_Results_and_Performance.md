# 09 — Complete Genuine Experimental & System Results

*(Strict Separation Notice: Model accuracy metrics, OCR error metrics, dataset audit benchmarks, and software pytest pass rates are intentionally kept separate. Hardcoded/illustrative values inside `generate_fig_7_1.py` are explicitly flagged vs. genuine empirical outputs.)*

---

## 1. Consolidated Results Summary Table

| Module Evaluated | Evaluation Metric | Actual Genuine Result | Evaluation Dataset / Split | Evaluation Method | Evidence ID |
|---|---|---|---|---|---|
| **`Bio_ClinicalBERT` Disease NER** | Validation F1 (Best Dev) | **`0.7417` (74.17%)** | NCBI Disease Dev (`100` docs, `23,969` tokens) | HuggingFace Trainer + `seqeval` (`NER_biobert.ipynb`, T4 GPU) | `RES-001` |
| **`Bio_ClinicalBERT` Disease NER** | Held-Out Test Precision | **`0.7016` (70.16%)** | NCBI Disease Test (`100` docs, `24,495` tokens) | `seqeval` entity-level exact span metric (`Cell 33`) | `RES-001` |
| **`Bio_ClinicalBERT` Disease NER** | Held-Out Test Recall | **`0.8657` (86.57%)** | NCBI Disease Test (`100` docs, `24,495` tokens) | `seqeval` entity-level exact span metric (`Cell 33`) | `RES-001` |
| **`Bio_ClinicalBERT` Disease NER** | Held-Out Test F1 | **`0.7751` (77.51%)** | NCBI Disease Test (`100` docs, `24,495` tokens) | `seqeval` entity-level exact span metric (`Cell 33`) | `RES-001` |
| **`Bio_ClinicalBERT` Disease NER** | Held-Out Test Token Accuracy | **`0.9673` (96.73%)** | NCBI Disease Test (`24,495` tokens, `93.36%` O-class) | Token classification accuracy (`Cell 33`) | `RES-001` |
| **DDI Mechanism Classifier** | Standard Stratified Test Acc / Macro-F1 / Brier | **`1.0000` / `1.0000` / `0.000085`** | DrugBank (`191,135` pairs: `28,671` test, `100%` template overlap) | `TfidfVectorizer` + `LogisticRegression` (`ddi_evaluation_report.json`) | `RES-002` |
| **DDI Mechanism Classifier** | Validation Baselines (Majority / Stratified) | Acc `0.3207` (Macro-F1 `0.0607`) / Acc `0.2016` (Macro-F1 `0.1238`) | DrugBank Val (`28,670` rows) | `DummyClassifier` (`ddi_evaluation_report.json`) | `RES-002` |
| **DDI Mechanism Classifier (Audit)** | **Template-Grouped Test Acc / Macro-F1 / W-F1** | **`0.6989` / `0.3681` / `0.6718`** | `24,601` test rows across **18 unseen templates** (0% template overlap) | `GroupShuffleSplit(0.20)` on drug-masked templates (`task-21390`) | `RES-002` |
| **DDI Mechanism Classifier (Audit)** | **Drug-Disjoint Test Acc / Macro-F1** | **`0.9998` / `0.9990`** | `71,774` test pairs (`1,701` drugs, 80/20 drug split) | Drug-disjoint split (`audit_ddi_classifier.py`, `task-21390`) | `RES-002` |
| **OCR Layout Section Heading Classifier** | Classification Accuracy | **`10 / 10` (`100.0%`)** | 10 canonical clinical report headings | `_classify_heading()` deterministic match (`evaluate_ocr_quality.py`) | `RES-003` |
| **OCR Quality (Low-Res 72 DPI Screen Capture)** | Average CER / WER (Baseline -> Enhanced) | **CER `40.73%` -> `24.39%` (-16.34 pts)**; **WER `66.44%` -> `29.67%` (-36.77 pts)** | `test_report.png` (8 sections synthetic report) | Levenshtein CER & WER (`OCR_NER_STANDARDIZATION_AUDIT_REPORT.md`) | `RES-003` |
| **OCR Quality (300 DPI PDF Mode)** | Full-Document CER / WER (Initial vs. Final Fixed) | Initial: **`2.14%` CER / `3.85%` WER**; Final (PSM 4, `scale=1.0`, `Merge` fixed): **`0.00%` CER / `0.00%` WER** | Synthetic 2-page PDF `TEST-RPT-001` (`1,734` ref chars / `247` ref words, 12 numeric fields) | Per-section Levenshtein & field audit (`calc_metrics.py`, `audit_and_validation_report.md`) | `RES-003` |
| **Multi-Terminology Standardization** | Clinical Test Set Resolution | **`10 / 10` (`100%`)** exact codes / expected rejections | Live `/api/v1/standardization` 10-case benchmark | Live HTTP verification (ICD-11 `5A11`, `BA00.Z`, `GB61.Z`, `5C80.Z`, RxNorm `316256`/`597970`, LOINC `4548-4`/`1558-6`/`2093-3`, `"short"` rejected) | `RES-004` |
| **PubMed Retrieval Precision Audit** | Direct Evidence Yield in Top-20 `esearch` Results | **`3 / 20` (`15%`)** direct concomitant evidence (`40%` comparator trials, `35%` irrelevant) | Query `aspirin AND warfarin AND bleeding` (`1,718` total hits) | Manual classification via NCBI `EFetch` (`aspirin_warfarin_evidence_audit.md`) | `RES-005` |
| **Apollo STEMI Real-Image E2E** | Entity, Recon, Profile & Biomarker Grounding | `4` meds, `Acute Inferior Wall Myocardial Infarction (STEMI)`, `Troponin I: 11.2ng/mL`, `CK-MB: 52 ng/mL`, `BNP: 210 pg/ml`, `LVEF: 42%`, `B Positive` | Uploaded report `#ed9b3891` (`2,431` OCR chars) | Live MongoDB & Chat service inspection (`2026-12-03`, `task-21227`) | `RES-006` |
| **Indian Pharmacy Catalog Seeding** | MongoDB SKU Ingestion Coverage | **`253,973 / 253,973` (`100%`)** seeded (`7,905` discontinued flagged) | `data/updated_indian_medicine_data.csv` | Bulk upsert into `pharmacy_catalog` (`seed_indian_medicine_catalog.py`) | `DAT-005` |

---

## 2. Detailed OCR Per-Section Benchmark (`RES-003`)

### A. 72 DPI Screen Capture (`OCR_NER_STANDARDIZATION_AUDIT_REPORT.md`)
| Section Name | Baseline Raw CER | Enhanced CER | Baseline Raw WER | Enhanced WER | Key Defect Fixed |
|---|---:|---:|---:|---:|---|
| Patient Information | 35.77% | **18.98%** | 52.17% | **21.74%** | Recovered `TEST-P001` & `TEST-RPT-001` |
| Clinical Summary | 28.57% | **22.14%** | 72.50% | **25.00%** | Clinical prose preserved |
| Presenting Complaints | 25.15% | **18.22%** | 36.00% | **20.00%** | Symptom clauses intact |
| Medical History | 58.20% | **35.55%** | 82.35% | **41.18%** | Negated history intact |
| Examination Table | 64.44% | **34.81%** | 81.82% | **27.27%** | All 5 vitals recovered |
| Laboratory Results Table | 67.18% | **33.59%** | 97.30% | **45.95%** | All 7 lab rows extracted (`LOL` -> `LDL`) |
| Assessment | 29.41% | **19.33%** | 56.25% | **31.25%** | All 4 diagnoses aligned |
| Plan | 17.12% | **12.50%** | 53.12% | **25.00%** | Disclaimer preserved |
| **Document Average** | **40.73%** | **24.39%** | **66.44%** | **29.67%** | **-36.77% WER reduction** |

### B. 300 DPI Native PDF Mode (`audit_and_validation_report.md`, `calc_metrics.py`)
After removing the 2x–4x Lanczos upscaling defect (`memati` artifact), switching table segmentation to `--psm 4`, adding 12px crop padding, and fixing n8n Page 2 propagation:
- **Overall Char Accuracy (`1,734` chars):** **`0.00%` CER (100.00% char match)** across all 9 section parts across Page 1 (9 layout regions) and Page 2 (3 layout regions).
- **Overall Word Accuracy (`247` words):** **`0.00%` WER (100.00% word match)**.
- **Quantitative Clinical Field Extraction:** **`12 / 12` (`100.0%`)** exact value recovery (BP `148/94`, HR `82`, Temp `98.4 °F`, BMI `29.8 kg/m²`, Glucose `142`, HbA1c `7.4%`, Total Chol `226`, LDL `148`, HDL `43`, Triglycerides `176`, Creatinine `0.9`).
- **Live n8n Execution Trace (#239–#243):** Avg OCR Confidence **`0.9541` (`95.41%`)**, 0 OCR failures, `17` Disease/Symptom entities extracted via Workflow 2, `status="processed"`, `clean_text = 1,946` chars.

---

## 3. Software Test Suite Pass Rates Summary
- **`2026-12-03` Live Verified Sub-Suites:** `test_clinical_hygiene_and_chat_modes.py` (**11/11 PASS**), `test_pipeline_ocr_route.py` (**5/5 PASS**), `test_pharmacy_store.py` (**11/11 PASS**), `test_hospital_patient_sharing.py` (**1/1 PASS**), `test_medication_safety_and_chatbot.py` (**26/29 PASS, 3 FAIL** on CTD comma stripping), Frontend `npx tsc --noEmit` (**0 errors**).
- **`2026-11-26` Phase 9 Full Snapshot:** **186 / 186 PASS** (`18/18` clinical interaction scenarios).

*(Conflict Flag: `fig_7_1_observed_outcomes.png` generated by `generate_fig_7_1.py` contains hardcoded illustrative baseline bars like `66.7%` and illustrative stage latencies `1.12s..1.25s = 9.64s total` that do NOT originate from an automated latency profiler — see `10` and `18`.)*

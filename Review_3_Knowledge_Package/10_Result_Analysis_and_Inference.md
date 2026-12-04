# 10 — Deep Result Analysis and Inference (8-Mark Evaluation Focus)

This document synthesizes the **empirical interpretation, failure-mode mechanics, comparative baselines, and inference limits** behind every quantitative and qualitative result observed in MediTra AI.

---

## 1. Bio_ClinicalBERT Disease NER Analysis (`MOD-001`, `RES-001`)

### What Was Evaluated & Observed
- `emilyalsentzer/Bio_ClinicalBERT` was fine-tuned on `593` official NCBI Disease training abstracts and evaluated once on the held-out `100`-document NCBI test split (`24,495` tokens) using strict `seqeval` entity-span scoring:
  - **Dev F1:** `0.7417` -> **Test F1:** **`0.7751`** (**Precision `0.7016`**, **Recall `0.8657`**, **Token Accuracy `0.9673`**).

### Technical Inference
1. **Precision–Recall Asymmetry (`86.57%` Recall vs. `70.16%` Precision):**
   - For clinical screening pipelines, higher recall (`0.8657`) is desirable because missing an active condition (*false negative*) poses greater safety risk than over-extracting a candidate span (*false positive*) that downstream filters can clean.
   - However, `70.16%` exact-span precision reveals **boundary & span-granularity errors** — directly observed in Notebook Cell 27 and real-world Apollo STEMI logs:
     - *Boundary/Modifier Splitting:* In Cell 27, ground truth `"Maternal uniparental disomy (UPD) for chromosome 15"` was split by the model into `"Maternal uniparental disomy"` (`0.897`) and `"UPD"` (`0.479`), lowering exact-match precision.
     - *Over-triggering on Anatomical/Symptom/Subword Tokens:* When applied out-of-domain to Apollo's emergency report `#ed9b3891`, raw Bio_ClinicalBERT predicted `"di"` (`0.62`), `"weakness"` (`0.72`), `"and jaw"` (`0.47`), and `"PCI"` (`0.51`) as `DISEASE` spans.
   - **Why Post-NER Clinical Hygiene Was Architecturally Necessary:** Raw NCBI-trained Bio_ClinicalBERT cannot separate symptoms, procedures, anatomical conjunctions, or negation without an auxiliary layer. Adding NegEx assertion scoping, subword fragment rejection, symptom/procedure reclassification, and section-header diagnosis rules cleanly suppressed 100% of those noise tokens in production (`test_apollo_stemi_ner_filtering_and_chat_record_hygiene` PASS).
2. **Token Accuracy (`96.73%`) vs. Entity F1 (`77.51%`) Warning:**
   - Because `93.36%` (`172,297 / 184,550`) of NCBI tokens carry label `O`, overall token accuracy (`96.73%`) is heavily inflated by majority-class `O` predictions; **`0.7751` entity-level F1** is the honest measure of extraction performance.
3. **Transfer Gap (Biomedical Abstracts -> Clinical Reports):**
   - NCBI Disease consists of PubMed scientific abstracts, whereas user uploads are tabular hospital reports/discharge summaries (`AH-2026-11873`). That domain shift explains why Bio_ClinicalBERT confidence dropped on terse acronyms like `"STEMI"` (`0.4442`), motivating lower confidence retention (`>=0.35`) for canonical diagnostic acronyms paired with deterministic regex/header extraction.

---

## 2. DDI Mechanism Classifier Self-Audit & Leakage Analysis (`MOD-002`, `RES-002`)

### Comparative Split Evidence (Observed `2026-12-03` via `audit_ddi_classifier.py`)

| Split / Baseline Method | Test Samples | Accuracy | Macro F1 | Weighted F1 | Interpretation |
|---|---:|---:|---:|---:|---|
| Majority Class Baseline (`DummyClassifier`) | 28,670 (Val) | `0.3207` | `0.0607` | `0.1558` | Class imbalance (`increased_risk_adverse_effects` = 32.07%, `other_interaction` = 1.34%) |
| Stratified Random Baseline (`DummyClassifier`) | 28,670 (Val) | `0.2016` | `0.1238` | `0.2013` | Random baseline performance |
| **Standard 70/15/15 Split (TF-IDF + LogReg)** | **28,671** | **`1.0000`** | **`1.0000`** | **`1.0000`** | **Artificially inflated** (`100.00%` sentence-template overlap; Brier Score `0.000085`) |
| **Drug-Entity Disjoint 80/20 Split** | **71,774** | **`0.9998`** | **`0.9990`** | **`0.9998`** | Drug names carry zero discriminative weight; DrugBank uses fixed prose frames regardless of drug identity |
| **Template-Grouped 80/20 Split (`GroupShuffleSplit`)** | **24,601** | **`0.6989`** | **`0.3681`** | **`0.6718`** | **True unseen-phrasing generalization** across 18 held-out templates (`0%` leakage) |

### Key Analytical Inference
1. **Circular Label Generation Proven:** Dataset preprocessing generated `mechanism` labels deterministically from regex/keyword patterns over `description`. Training TF-IDF + Logistic Regression to map `description -> mechanism` across `191,135` rows composed of only **90 unique templates** achieved `1.0000` test F1 only because all `28,671` test descriptions shared templates seen in training.
2. **Sharp Generalization Drop Under Strict Unseen-Template Split:** When holding out `18` completely unseen templates, Macro-F1 collapsed from **`1.0000` to `0.3681`** (`0.00` F1 on `increased_metabolism`, `increased_serum_concentration`, and `other_interaction`), proving TF-IDF memorizes specific verb templates (`"metabolism ... can be increased"`).
3. **Architectural Design Validation:** Because of this audit (`audit_ddi_classifier.py`), MediTra AI **does NOT treat classifier probabilities as drug-interaction risk scores**. Instead, **O(1) exact canonical pair lookup** in `medication_safety.db` acts as the authoritative system of record, while ML serves purely as a helper labeler for phrasing categories.

---

## 3. OCR Resolution, Segmentation & Multi-Column Layout Analysis (`RES-003`)

### Comparative Outcome Analysis
1. **Why 72 DPI Fails Disproportionately on Quantitative Values (`67.18%` CER -> `33.59%` on Labs; `0.00%` at 300 DPI):**
   - At ~67–72 DPI (`552×937 px`), serif numerals and sans-serif letterforms are only 7–10 px tall. Tesseract bridged `D` into `O` (`LDL -> LOL`), `1` into `4` (`142 -> 442`), `6` into `8` (`226 -> 228`), and `9` into `0` (`29.8 -> 20.8`).
   - Switching to **300 DPI native rasterization** (`2481×3508 px`) plus removing over-aggressive Lanczos 2x–4x scaling (`memati` distortion when crop widths hit ~3988 px) and switching tables from `--psm 6` (single block) to `--psm 4` (variable-size column block) drove CER/WER on `TEST-RPT-001` from `2.14%/3.85%` -> **`0.00%/0.00%`** across `12/12` numeric fields.
2. **Real-World Two-Column Hospital Report Discovery (`#ed9b3891`, `2026-12-03`):**
   - Even with 300 DPI/Tesseract optimizations, **layout detection becomes the bottleneck** on visually stylized two-column hospital PDFs/images (like Apollo Hospitals `AH-2026-11873`). DocLayNet (`deformable-detr`) omitted the top color-banner metadata (`Blood Group : B Positive`) and right-column **Cardiac Biomarkers** (`Troponin I`, `CK-MB`, `BNP`) & **Vitals**, causing the chatbot to miss lab values completely until full-page OCR and uncovered Header/Band/Column gap recovery were added.
   - **Inference:** Object-detection layout croppers must always be paired with uncovered-region gap recovery sweeps so omitted bounding boxes never cause silent clinical data loss.

---

## 4. Literature Grounding & Hallucination Prevention Analysis (`RES-005`)
- **PubMed Search Volume Trap:** Broad `esearch` queries returned `1,718` articles for `aspirin + warfarin + bleeding`, yet `EFetch` inspection showed only **`15%` (`3/20`)** tested simultaneous administration while **`40%` (`8/20`)** were monotherapy comparator trials (e.g., PEPPER $n=15,317$).
- **CTD Database Composition Trap:** `88.45%` (`838,660 / 948,153`) of indexed CTD rows represent computational gene-overlap inferences (`InferenceScore`), not clinical contraindications (`109,493` direct rows).
- **Inference:** Grounding medical chatbots merely by attaching raw PubMed hit counts, DrugBank NAR overview URLs, or unfiltered CTD links creates systematic over-alerting and false citations. Explicit 3-tier status decoupling (`VERIFIED` vs. `REVIEW_REQUIRED` vs. `NOT_FOUND`) + strict URL/PMID whitelisting directly eliminates these errors.

---

## 5. Software Verification & Remaining Regression Debt (`TST-002C`)
- While new hygiene, OCR, 3D pharmacy, and hospital-sharing suites pass `100%` (`28/28` across `test_clinical_hygiene_and_chat_modes`, `test_pipeline_ocr_route`, `test_pharmacy_store`, `test_hospital_patient_sharing`), running the older `test_medication_safety_and_chatbot.py` today surfaced **3 failures (`26/29`)** caused by comma stripping in `normalize_disease_name("Diabetes Mellitus, Type 2")` -> `"diabetes mellitus type 2"` mismatching comma-preserving keys `"diabetes mellitus, type 2"` and `"acidosis, lactic"` in `ctd_evidence`.
- **Inference:** Normalization changes intended for clinical NER robustness had a subtle regression impact on legacy MeSH comma-formatted disease lookups in SQLite CTD queries — illustrating the necessity of full-suite regression runs whenever normalization regexes evolve.

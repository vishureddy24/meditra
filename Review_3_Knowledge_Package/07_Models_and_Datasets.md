# 07 — AI/ML Models and Datasets

---

## 1. AI / ML Models Used in MediTra AI

### Model 1 (`MOD-001`): Fine-Tuned `Bio_ClinicalBERT` Disease NER
- **Base Checkpoint:** `emilyalsentzer/Bio_ClinicalBERT` (`BertForTokenClassification`, 12 hidden layers, hidden size `768`, `12` attention heads, vocab size `28,996`, max position embeddings `512`, GELU activation, dropout `0.1`).
- **Saved Local Model Path:** `ml/medical_ner_final/` (`model.safetensors` `430.91 MB`, `config.json`, `tokenizer.json`, `label_mappings.json`, `training_configuration.json`, `training_args.bin`). *(Note: `ml/models/medical_ner/` is empty except `.gitkeep`; runtime loads `ml/medical_ner_final/`.)*
- **Status:** Fine-tuned (`PRETRAINED -> FINE-TUNED`), evaluated on held-out test set in Google Colab, deployed in FastAPI (`backend/app/services/disease_ner_service.py`).
- **Task & Labels:** 3 BIO token labels only (`0: O`, `1: B-DISEASE`, `2: I-DISEASE`). Does not natively tag medicines, symptoms, labs, dosages, or procedures (those rely on hybrid regex/allowlists + NegEx + standardization in downstream services).
- **Training Hardware & Environment (`NER_biobert.ipynb`):** Google Colab `Tesla T4` GPU, CUDA `12.8`, Python `3.13.15`, PyTorch `2.11.0+cu128`, Transformers `5.16.1`, Datasets `4.0.0`, Evaluate `0.4.6`.
- **Hyperparameters (`training_configuration.json`):**
  - `seed`: `42`
  - `learning_rate`: `2e-5`
  - `train_batch_size`: `16`, `eval_batch_size`: `16`
  - `epochs`: `5`
  - `weight_decay`: `0.01`
  - `fp16`: `True`
  - `max_length`: `128` during Colab training; `ml/scripts/train_ner.py` also provides reproducible CLI script (`epochs=3.0`, `lr=5e-5`, `batch_size=8`, `max_length=512`).
- **Preprocessing & Alignment:** Word-level tokenization mapped via `AutoTokenizer(..., is_split_into_words=True)`; first subword receives word BIO tag, continuation subwords & special tokens receive `-100` (excluded from loss/seqeval scoring).
- **Actual Colab Evaluation Metrics (`seqeval`, Official NCBI Disease Splits — `RES-001`):**
  - **Best Validation F1 (Dev, 100 docs):** `0.7417` (`0.7417027417027416`)
  - **Held-Out Test Precision (100 docs):** `0.7016` (`0.7016129032258065`)
  - **Held-Out Test Recall (100 docs):** `0.8657` (`0.8656716417910447`)
  - **Held-Out Test F1 (100 docs):** `0.7751` (`0.7750556792873052`)
  - **Held-Out Test Token Accuracy:** `0.9673` (`0.9672808132147395`)
  - *(Epoch-by-epoch loss tables were not separately logged in Cell 33; Colab stdout summary preserved in `evidence/model_evaluation/bio_clinicalbert_colab_training_summary.txt`.)*
- **Runtime Inference:** Sliding word windows (`max_words_per_chunk=80`, `word_overlap=20`, max tokens `512`, `torch.no_grad()`), minimum token probability confidence (`min(confidences)`), character offset preservation, NegEx assertion scoping, symptom/procedure separation.

### Model 2 (`MOD-002`): Auxiliary DDI Pharmacological Mechanism Classifier
- **Architecture:** `TfidfVectorizer(ngram_range=(1, 2), max_features=12000, sublinear_tf=True, strip_accents="unicode", lowercase=True, stop_words="english")` + `LogisticRegression(C=2.0, class_weight="balanced", max_iter=500, random_state=42, solver="lbfgs")` over **8 classes**.
- **Saved Artifacts:** `backend/models/medication_safety/` (`ddi_vectorizer.joblib` `593 KB`, `ddi_classifier.joblib` `769 KB`, `ddi_label_mapping.json`, `ddi_evaluation_report.json`).
- **Dataset & Split (`train_ddi_model.py`):** `191,135` unique canonical DrugBank pairs -> Stratified **70% Train (`133,794`) / 15% Validation (`28,670`) / 15% Held-Out Test (`28,671`)**. Vectorizer fit strictly on training text.
- **Baselines (`baselines_val`):**
  - Majority Class (`DummyClassifier`): Accuracy `0.3207`, Macro-F1 `0.0607`, Weighted-F1 `0.1558`.
  - Stratified Random (`DummyClassifier`): Accuracy `0.2016`, Macro-F1 `0.1238`, Weighted-F1 `0.2013`.
- **Standard Evaluation (`ddi_evaluation_report.json`):** Val & Test Accuracy `1.0000`, Macro-Precision `1.0000`, Macro-Recall `1.0000`, Macro-F1 `1.0000` (`28,671` test rows), Multi-class Brier Score `0.000085`.
- **Independent Anti-Leakage Audit (`audit_ddi_classifier.py`, executed `2026-12-03` — `RES-002`):**
  - Discovered `191,135` DrugBank descriptions collapse to **90 unique sentence templates** (`100.00%` template overlap between train and standard test split).
  - **Template-Grouped Split (`GroupShuffleSplit` 80/20 on masked templates):** Accuracy **`0.6989`**, Macro-F1 **`0.3681`**, Weighted-F1 **`0.6718`** (`166,534` train / `24,601` test across 18 unseen templates).
  - **Drug-Entity Disjoint Split (`1,701` unique drugs, 80/20 drug split):** Accuracy **`0.9998`**, Macro-F1 **`0.9990`**, Weighted-F1 **`0.9998`**.
- **Inference Role:** Explicitly restricted to categorizing interaction mechanism descriptions on retrieved DrugBank records; **never** predicts de novo DDI existence or substitutes for `O(1)` canonical lookup.

### Model 3 (`MOD-003`): Document Layout Object Detector (`DocLayNet`)
- **Model Identifier:** `Aryn/deformable-detr-DocLayNet` via HuggingFace `transformers.pipeline("object-detection")` (`pipeline_routes.py` line 287).
- **Status:** Pretrained off-the-shelf (`PRETRAINED`), lazy-loaded singleton; **not fine-tuned** in this repo.
- **Role & Mitigation:** Segments 300 DPI page images into layout boxes mapped to 10 clinical section headings (`_classify_heading`), reinforced with footer recovery and uncovered Header/Band/Column gap recovery so multi-column labs are not lost.

### Model 4 (`MOD-004`): Dual OCR Engine (`PaddleOCR-VL-1.6` & Tesseract)
- **Models:** `PaddleOCRVL(pipeline_version="v1.6", use_queues=False)` (0.9B vision-language pipeline, `paddleocr_vl_service.py`) and local `Tesseract-OCR` (`--psm 4` / `--psm 3` dual-pass fallback).
- **Status:** Pretrained (`OCR_ENGINE` defaults to `"tesseract"` in `settings.py` for fast CPU stability on Windows; PaddleOCR-VL loads lazily when selected).
- **Calibration Distinction:** PaddleOCR-VL markdown outputs without layout box scores return `confidence=0.50` with `calibrated=False`; box-backed outputs return mean detection box score (`calibrated=True`).

### Model 5 (`MOD-005`): Generative LLM (`gemini-2.5-flash`) + Custom TF Cosine RAG
- **LLM:** Google `gemini-2.5-flash` (`gemini_service.py`, `google-generativeai` library, with exponential backoff on HTTP `429`).
- **RAG Retriever (`rag_service.py`):** Pure-Python normalized term-frequency (TF) vector cosine similarity (`score > 0.05`, `top_k=2`) over a **5-document curated internal corpus** (`MEDICAL_KNOWLEDGE_BASE`: Diabetes, Hypertension, CKD, Rheumatoid Arthritis, Acute Appendicitis). No external vector DB is used; clinical facts come deterministically from MongoDB, Neo4j, and `medication_safety.db`.

---

## 2. Datasets Used & Inventory

| ID | Dataset Name | Local Path | Size / Verified Records | Labels / Format | Usage in MediTra AI |
|---|---|---|---|---|---|
| **DAT-001** | **NCBI Disease Corpus** (`Train`, `Dev`, `Test`) | `data/dataset/NCBI*set_corpus.txt` & `ml/processed_data/ncbi_disease/` | **793 docs total** (`593` train / `136,086` tokens; `100` dev / `23,969` tokens; `100` test / `24,495` tokens; **184,550** total BIO tokens: `O=172,297`, `B=5,125`, `I=7,128` -> `6.6394%` disease tokens) | PubTator -> BIO JSONL (`O`, `B-DISEASE`, `I-DISEASE`; maps `DiseaseClass`, `SpecificDisease`, `CompositeMention`, `Modifier`) | Fine-tuning & official test evaluation of `Bio_ClinicalBERT` Disease NER (`NER_biobert.ipynb`, `train_ner.py`, `evaluate_ner.py`). |
| **DAT-002** | **DrugBank 6.0 DDI Dataset** | `data/dataset/db_drug_interactions.csv` (`22.08 MB`) -> `medication_safety.db` | **191,541 raw rows** -> **191,135 canonical pairs** across **1,701 unique drugs** | CSV (`Drug 1`, `Drug 2`, `Interaction Description`); rule-mapped into 8 mechanism classes for SQLite & ML classifier | Primary O(1) DDI safety lookup + DDI Mechanism Classifier training/audit (`train_ddi_model.py`, `audit_ddi_classifier.py`). |
| **DAT-003** | **Drug-to-Food Interactions Dataset** | `data/dataset/Drug to Food interactions Dataset.json` (`602 KB`) -> `medication_safety.db` | **1,423 unique drugs** / **2,512 interaction statements** (avg `1.77`/drug, `87.12` chars/statement) | JSON (`name`, `reference`, `food_interactions`) categorized across food categories (`alcohol`: 386, `herbs`: 374, `grapefruit`: 194, `dairy_calcium`: 81, `caffeine`: 56, `vitamin_k`: 26, etc.) | Active Drug–Food interaction screening (`dfi_service.py`, `evidence_source_service.py`). |
| **DAT-004** | **Comparative Toxicogenomics Database (CTD)** | `data/dataset/CTD_chemicals_diseases.csv` (`913 MB`) -> `medication_safety.db` | **9,831,724 scanned rows** -> **948,153 indexed rows** (`109,493` curated direct evidence [`therapeutic` / `marker/mechanism`]; `838,660` high-confidence gene-inferred rows) | CSV (`ChemicalName`, `ChemicalID`, `DiseaseName`, `DiseaseID`, `DirectEvidence`, `InferenceGeneSymbol`, `InferenceScore`, `PubMedIDs`) | Drug–disease evidence grounding & strict inferred-vs-contraindication separation (`drug_disease_service.py`). |
| **DAT-005** | **Indian Retail Medicine Dataset** | `data/updated_indian_medicine_data.csv` (`44.95 MB`) | **253,973 retail SKUs** (`7,905` marked discontinued; `246,068` active) | CSV (`id`, `name`, `price`, `Is_discontinued`, `manufacturer_name`, `type`, `pack_size_label`, `short_composition1/2`, `salt_composition`, `medicine_desc`, `side_effects`, `drug_interactions`) | Seeded **100% (253,973 docs)** into MongoDB `pharmacy_catalog` (`seed_indian_medicine_catalog.py`) powering 3D Pharmacy search & dispensing validation. |
| **DAT-006** | **LOINC 2.82 Core Table** | `data/Loinc_2.82/Loinc_2.82/LoincTableCore/LoincTableCore.csv` | **109,325 clinical lab terms** | Standard CSV core table (`LOINC_NUM`, `COMPONENT`, `PROPERTY`, `SYSTEM`, etc.) | Schema reference for `loinc_service.py` common lab test dictionary (`COMMON_LOINC_TESTS`) alongside live Regenstrief API. |
| **DAT-007** | **MedMentions Full Corpus** *(Archival / Unused)* | `data/full/` (`corpus_pubtator.txt.gz`, `6.9 MB`) | 60%/20%/20% PubTator splits (`ReadMe.md`) | PubTator UMLS entity corpus | Stored in `data/full/`; **NOT** trained or integrated in current Bio_ClinicalBERT scripts (**Unused / Potential Future Dataset**). |

*(Licensing Note: NCBI Disease Corpus and CTD are public NIH biomedical resources [CTD NIEHS U24ES028656]; LOINC 2.82 carries `LoincLicense_5.8.txt`; DrugBank 6.0 CSV is explicitly flagged with academic/non-commercial research attribution required in `SOURCE_REGISTRY["DRUGBANK_6"]`.)*

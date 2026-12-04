# 02 — Complete Literature Review & Evidence Base

## 1. Inspection Scope & Source Honesty Notice
No standalone university literature-survey Word/PDF document or downloaded full-text IEEE/ACM research-paper PDFs were present inside the repository workspace during inspection (`LIT-MISSING` logged in `18_Missing_Information_and_Conflicts.md`). However, **primary peer-reviewed literature, pretrained model publications, biomedical database papers, and live NCBI PubMed / PMC BioC evidence audits** ARE directly embedded and cited in verified repository artifacts:
1. **Model Card Inspected (`Full Local Card`):** `ml/models/base/Bio_ClinicalBERT/README.md` (`evidence/research/bio_clinicalbert_base_model_card.md`).
2. **Primary Literature Audit Inspected (`Full EFetch Abstract + Verbatim Excerpt Inspection`):** `aspirin_warfarin_evidence_audit.md` and `_local_archive/scratch/direct_clinical_studies.json` (`evidence/research/`).
3. **Canonical Pharmacology & Database Registry (`Metadata & Code Citations`):** `SOURCE_REGISTRY` in `backend/app/services/evidence_source_service.py` (`IMP-011`).
4. **Referenced Models / Standards Used in Implementation (`Secondary Architecture References`):** `DocLayNet` (`Aryn/deformable-detr-DocLayNet`), `PaddleOCR-VL-1.6`, `NCBI Disease Corpus`, `WHO ICD-11 MMS`, `NLM RxNorm`, `Regenstrief LOINC 2.82`.

---

## 2. Detailed Analysis of Verified Research Papers & Primary Studies

### LIT-001 — Publicly Available Clinical BERT Embeddings (`Bio_ClinicalBERT`)
- **Authors:** Emily Alsentzer, John R. Murphy, Willie Boag, Wei-Hung Weng, Di Jin, Tristan Naumann, Matthew B. A. McDermott *(Primary author Alsentzer et al. verified from model card link & arXiv ID `1904.03323`; co-author full list NOT stored locally inside `README.md` — flagged for confirmation if cited individually)*.
- **Title:** *Publicly Available Clinical BERT Embeddings* (`Bio_ClinicalBERT`)
- **Year / Venue:** 2019, *NAACL Clinical NLP Workshop 2019* (`arXiv:1904.03323`).
- **Inspection Level:** Model card metadata & pretraining parameters fully inspected in `ml/models/base/Bio_ClinicalBERT/README.md`; full PDF text NOT in workspace.
- **Methodology & Models:** Initialized from `BioBERT-Base v1.0 (+ PubMed 200K + PMC 270K)` (12-layer BERT-Base, hidden size 768, 12 attention heads, vocab 28,996) and continually pretrained on all **MIMIC-III** clinical `NOTEEVENTS` notes (~880M words, SciSpacy sentence splitting, max sequence length 128, batch size 32, lr `5e-5`, 150,000 steps on GeForce GTX TITAN X 12 GB).
- **Relevance & Adoption in MediTra AI:** Directly used as the frozen backbone (`emilyalsentzer/Bio_ClinicalBERT`) fine-tuned on NCBI Disease Corpus in `ml/notebooks/NER_biobert.ipynb` and deployed in `disease_ner_service.py`. MediTra AI adds **sliding-window word chunking (`max_words=80, overlap=20`)**, **NegEx clinical assertion scoping**, and **symbol/procedure separation** to overcome MIMIC-III domain limits and 128/512 token ceilings.

### LIT-002 — BioBERT: A Pre-Trained Biomedical Language Representation Model
- **Citation Identifier:** `arXiv:1901.08746` (*BioBERT*, Jinhyuk Lee et al., linked in `ml/models/base/Bio_ClinicalBERT/README.md` line 13; journal year/details not embedded verbatim in workspace files).
- **Inspection Level:** Linked upstream foundation model card reference only.
- **Methodology & Role:** Domain-specific pretraining of BERT on PubMed abstracts and PMC full-text articles (`BioBERT-Base v1.0 + PubMed 200K + PMC 270K`), serving as initialization weights for `Bio_ClinicalBERT`.

### LIT-003 — DrugBank 6.0: The DrugBank Knowledgebase for 2024
- **Authors:** Knox C, Wilson M, Klinger CM, et al. (`SOURCE_REGISTRY["DRUGBANK_6"]` in `evidence_source_service.py`).
- **Title:** *DrugBank 6.0: the DrugBank Knowledgebase for 2024*
- **Year / Venue / DOI:** Jan 5, 2024, *Nucleic Acids Research*, 52(D1): D1265–D1275, DOI: `10.1093/nar/gkad976` (`https://academic.oup.com/nar/article/52/D1/D1265/7338784`).
- **Inspection Level:** Citation metadata & local data extracts (`db_drug_interactions.csv` 191,541 rows; `Drug to Food interactions Dataset.json` 1,423 drugs / 2,512 statements) directly inspected; full NAR PDF not in workspace.
- **Limitations Found in Workspace Audit (`audit_ddi_classifier.py`):**
  1. DDI CSV (`Drug 1, Drug 2, Interaction Description`) contains **no explicit clinical severity column** and **no primary PMID per pair**.
  2. Descriptions are generated across **only 90 rigid phrasing templates** (`100%` template overlap on standard train/test split).
  3. **MediTra Guardrail:** NAR overview PMID (`29126136` / database release paper) is strictly **blocked** from acting as direct pair-specific clinical interaction evidence (`test_generic_drugbank_publication_url_not_accepted_as_interaction_evidence`).

### LIT-004 — Comparative Toxicogenomics Database (CTD): Update 2023
- **Authors:** Davis AP, Wiegers TC, Johnson RJ, et al. (`SOURCE_REGISTRY["CTD"]`).
- **Title:** *The Comparative Toxicogenomics Database: update 2023*
- **Year / Venue / DOI:** Jan 6, 2023, *Nucleic Acids Research*, 51(D1): D1257–D1262, DOI: `10.1093/nar/gkac833`.
- **Inspection Level:** Metadata citation + full `CTD_chemicals_diseases.csv` schema & 9,831,724-row scan inspected (`948,153` indexed rows in `medication_safety.db`).
- **Key Domain Distinction Adopted:** CTD distinguishes `DirectEvidence` (`therapeutic`, `marker/mechanism` = 109,493 indexed rows) from **computational gene-network `Inferred` associations** (838,660 indexed rows). Treating inferred gene overlaps as clinical contraindications causes false alarms; MediTra AI enforces semantic isolation (`inferred_gene_association` -> `INSUFFICIENT_EVIDENCE` / `LOW`, never contraindicated).

### LIT-005 — openFDA: Open-Source Platform for FDA Structured Data
- **Authors:** Kass-Hout TA, Xu Z, Mohebbi M, et al. (`SOURCE_REGISTRY["OPENFDA"]`).
- **Title:** *OpenFDA: an open-source platform for searching and analyzing FDA structured data*
- **Year / Venue:** May 2016, *Journal of the American Medical Informatics Association (JAMIA)*, 23(3): 596–600.
- **Relevance:** Registered source metadata for FDA drug product labeling (`https://api.fda.gov/drug/label.json`); note that live runtime retrieval in `evidence_source_service.py` primarily uses SQLite DrugBank/CTD + PubMed E-utilities + DailyMed SPL v2 (media service), while openFDA live query calls are NOT actively invoked at inference time (`Partially integrated / Metadata registered`).

### LIT-006 — ARIES-HM3 Randomized Clinical Trial (Aspirin + Warfarin)
- **Authors:** Mehra MR, Netuka I, Uriel N, Katz JN, et al.
- **Title:** *Aspirin and Hemocompatibility Events With a Left Ventricular Assist Device in Advanced Heart Failure: The ARIES-HM3 Randomized Clinical Trial*
- **Year / Venue / PMID:** Dec 12, 2023, *JAMA*, 330(22): 2171–2181, **PMID `37950897`**.
- **Inspection Level:** **Live NCBI EFetch XML abstract & verbatim excerpts verified** (`evidence/research/aspirin_warfarin_evidence_audit.md`, `direct_clinical_studies.json`).
- **Reported Numerical Findings:** Multicenter double-blind RCT ($n = 628$ across 51 centers in 9 countries). Aspirin avoidance alongside VKA (warfarin) reduced nonsurgical bleeding events with **Relative Risk `0.66` (95% CI `0.51–0.85`, `P = 0.002`)** without increasing thromboembolic events.
- **Relevance to MediTra AI:** Empirically anchors why `Aspirin + Warfarin` is classified as **`major` severity** with **`HIGH` primary literature quality** vs. standalone DrugBank secondary monograph entries (`MODERATE` quality + `REVIEW_REQUIRED`).

### LIT-007 — PRAISE-HM3 Multicenter Registry Cohort
- **Authors:** Sheikh FH, Molina EJ, Jorde UP, Byku MP, et al.
- **Title:** *Real-World Adoption and Associated Outcomes of Aspirin Avoidance After HeartMate 3 Implantation: The PRAISE HM3 Study*
- **Year / Venue / PMID:** Oct 12, 2026, *Journal of Cardiac Failure*, **PMID `42863594`** *(exact timestamped live EFetch artifact record stored in `aspirin_warfarin_evidence_audit.md`)*.
- **Reported Numerical Findings:** $n = 3,365$ patients across 30 US health systems (Truveta EHR network). Major nonsurgical bleeding occurred in **22.0%** (aspirin) vs. **15.0%** (aspirin avoidance) (**unadjusted HR `0.65`, 95% CI `0.45–0.94`; adjusted HR `0.82`, 95% CI `0.54–1.26`**).

### LIT-008 — DIOAC-GIB Bleeding Risk Meta-Analysis & Model
- **Authors:** Gomez-Lumbreras A, Tawfik AG, Reese T, Witt DM, Del Fiol G.
- **Title:** *A Model for Estimating the Risk of Gastrointestinal Bleeding for Patients on Oral Anticoagulants and Interacting Medications*
- **Year / Venue / PMID:** Nov 2026, *Pharmacotherapy*, **PMID `42927649`**.
- **Reported Numerical Findings:** Pharmacodynamic OAC DDI meta-analysis reporting GI bleeding risk with concomitant **aspirin (`OR = 1.31`, 95% CI `0.93–1.85`)**, **antiplatelet agents (`OR = 1.97`, 95% CI `1.73–2.25`)**, and **corticosteroids (`OR = 1.69`, 95% CI `1.53–1.87`)**.

### LIT-009 — Unchecked Literature Retrieval Trap (`esearch.count` vs. Relevance)
- **Empirical Audit Finding (`evidence/research/aspirin_warfarin_evidence_audit.md`):** Querying NCBI PubMed with `("aspirin"[Title/Abstract]) AND ("warfarin"[Title/Abstract]) AND ("bleeding" OR "hemorrhage")` returns **1,718 hits**, yet manual clinical classification of the top 20 results revealed:
  - **Only 3/20 (15%)** were direct concomitant aspirin + warfarin clinical evidence.
  - **8/20 (40%)** were comparator/class-level monotherapy trials (e.g., PEPPER RCT $n=15,317$, PMID `43013818` comparing Aspirin vs. Warfarin vs. Rivaroxaban monotherapy).
  - **7/20 (35%)** were irrelevant to simultaneous use.
- **Architectural Implication:** Blind LLM/RAG systems treating raw PubMed hit counts or arbitrary PMIDs (e.g. `12345678`) as evidence introduce severe clinical false positives.

---

## 3. Comparative Literature Analysis Table

| Reference | Methodology / Scope | Key Findings / Reported Results | Limitations Identified | Relevance to MediTra AI |
|---|---|---|---|---|
| **Alsentzer et al. (2019)** `Bio_ClinicalBERT` *(arXiv:1904.03323, Model Card)* | Continual MLM/NSP pretraining of BioBERT on ~880M MIMIC-III clinical note words (`max_len=128`, 150K steps) | Enables clinical-domain token representations for NER & NLI tasks | Pretrained up to 128 tokens on ICU notes; base model alone does not output assertion/negation or ICD-11 codes | Core NER backbone fine-tuned on NCBI Disease Corpus + wrapped with 80-word sliding windows & NegEx assertions |
| **Lee et al. (2019)** `BioBERT` *(arXiv:1901.08746, Model Card Link)* | Domain pretraining on PubMed + PMC full texts | Strong biomedical terminology representation | Abstract-level scientific prose differs from terse noisy OCR clinic tables | Initialization weights upstream of `Bio_ClinicalBERT` |
| **Knox et al. (2024)** `DrugBank 6.0` *(NAR, DOI `10.1093/nar/gkad976`)* | Curated pharmacology DDI & food interaction repository | 191,135 canonical DDI pairs across 1,701 drugs; 1,423 DFI drug records | DDI CSV lacks severity labels & PMIDs; only 90 synthetic sentence templates; secondary database ≠ RCT | Primary O(1) SQLite DDI/DFI knowledgebase with templated mechanism audit & strict NAR-overview citation blocking |
| **Davis et al. (2023)** `CTD` *(NAR, DOI `10.1093/nar/gkac833`)* | Curated & inferred chemical–disease–gene network | 9.83M total rows (`948,153` indexed): separates direct (`therapeutic`, `marker/mechanism`) from gene-inferred rows | 88.45% (`838,660 / 948,153`) are gene-overlap inferences, NOT clinical contraindications | Enforces strict CTD taxonomy separation preventing inferred gene links from triggering false contraindication alerts |
| **Kass-Hout et al. (2016)** `openFDA` *(JAMIA)* | Public FDA structured drug labeling API architecture | Standardizes structured SPL adverse event / labeling queries | Network-dependent JSON queries; not a full patient-scoped safety engine by itself | Registered canonical metadata source (`SOURCE_REGISTRY["OPENFDA"]`); live query wiring remains future extension |
| **Mehra et al. (2023)** `ARIES-HM3` *(JAMA, PMID `37950897`)* | Multicenter double-blind RCT ($n=628$) | Aspirin avoidance reduced bleeding (`RR 0.66`, `P=0.002`) without thrombosis increase | LVAD population-specific trial context | Ground-truth primary RCT validating `major` bleeding risk & `HIGH` evidence tier for Aspirin + Warfarin |
| **Sheikh et al. (2026)** `PRAISE-HM3` *(PMID `42863594`)* | Multicenter EHR retrospective cohort ($n=3,365$) | Major bleeding `22.0%` vs. `15.0%` without aspirin (`HR 0.65` unadj.) | Retrospective confounding possible (`adj. HR 0.82`) | Real-world corroboration of RCT bleeding finding under `evidence_source_service` |
| **Gomez-Lumbreras et al. (2026)** `DIOAC-GIB` *(PMID `42927649`)* | Systematic review, meta-analysis & risk model | OAC + Aspirin `OR=1.31`, Antiplatelets `OR=1.97` for GI bleeding | Observational/meta-analytic heterogeneity | Supports pharmacodynamic DDI bleeding risk stratification in safety summaries |
| **Top-20 PubMed Audit** *(Internal, `LIT-009`)* | Empirical classification of 1,718 `esearch` hits via `EFetch` | Only **15% (3/20)** of top hits corroborate concomitant Aspirin + Warfarin interaction; **35% irrelevant** | Keyword co-occurrence conflates monotherapy comparators (`n=15,317` PEPPER trial) with co-administration | Justifies whitelist/abstract verification & disqualifying unrelated PMIDs (e.g. `12345678`) |

---

## 4. Open Questions & Literature Gaps Identified
1. **Severity-Unlabeled Pharmacological Tables:** Curated open DDI tables lack standardized clinical severity grading and pair-level primary citations (`DrugBank 6.0` CSV).
2. **Conflation of Computational Associations with Contraindications:** Gene-inferred CTD rows (`88.45%`) and mechanistic asthma/leukotriene notes risk over-alerting ordinary asthma against Aspirin (~90–95% tolerability unless AERD/Samter's triad is confirmed).
3. **OCR Failure on Low-Resolution Clinical Tables:** Document layout detectors skip dense two-column lab headers (`Blood Group`, `Cardiac Biomarkers`) and small fonts (`LDL` -> `LOL`) without targeted upscaling, PSM selection, and gap-recovery sweeps.
4. **LLM Citation & Missing-Record Fallacy:** Standalone LLMs fabricate PMIDs or equate `"not found in database"` with `"confirmed safe"`.

*(Note: Academic papers for `Aryn/deformable-detr-DocLayNet` and `PaddleOCR-VL` are referenced via HuggingFace/PaddleOCR library checkpoints in code (`pipeline_routes.py`, `paddleocr_vl_service.py`), as their original PDF manuscripts are not stored in the repository; exact paper citations for those two components should be added by the student from original sources if included in Review 3 slides.)*

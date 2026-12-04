# 15 — Verified References (IEEE Format Where Complete)

All references below are verified strictly from workspace files (`ml/models/base/Bio_ClinicalBERT/README.md`, `backend/app/services/evidence_source_service.py`, `evidence/research/aspirin_warfarin_evidence_audit.md`, `ml/README.md`, `data/`). Incomplete bibliographic fields not stored locally are explicitly flagged rather than guessed.

---

## 1. Research Papers & Clinical Literature (Cited in Codebase / Audits)

[1] E. Alsentzer et al., "Publicly Available Clinical BERT Embeddings," *Proceedings of the 2nd Clinical Natural Language Processing Workshop (NAACL Clinical NLP)*, 2019. Available: https://arxiv.org/abs/1904.03323 *(Model card verified locally at `ml/models/base/Bio_ClinicalBERT/README.md`; exact co-author names & page numbers not stored in local repo).*

[2] J. Lee et al., "BioBERT: a pre-trained biomedical language representation model for biomedical text mining," arXiv:1901.08746, 2019. Available: https://arxiv.org/abs/1901.08746 *(Linked as base initialization model in `ml/models/base/Bio_ClinicalBERT/README.md`; journal venue/volume/pages not stored locally).*

[3] A. E. W. Johnson et al., "MIMIC-III, a freely accessible critical care database," *Scientific Data*, vol. 3, art. 160035, 2016. Available: https://www.nature.com/articles/sdata201635 *(Linked in `Bio_ClinicalBERT` model card).*

[4] C. Knox, M. Wilson, C. M. Klinger, et al., "DrugBank 6.0: the DrugBank Knowledgebase for 2024," *Nucleic Acids Research*, vol. 52, no. D1, pp. D1265–D1275, Jan. 2024, doi: `10.1093/nar/gkad976`. Available: https://academic.oup.com/nar/article/52/D1/D1265/7338784 *(Source citation verified in `SOURCE_REGISTRY["DRUGBANK_6"]`).*

[5] A. P. Davis, T. C. Wiegers, R. J. Johnson, et al., "The Comparative Toxicogenomics Database: update 2023," *Nucleic Acids Research*, vol. 51, no. D1, pp. D1257–D1262, Jan. 2023, doi: `10.1093/nar/gkac833`. Available: https://academic.oup.com/nar/article/51/D1/D1257/6763442 *(Source citation verified in `SOURCE_REGISTRY["CTD"]`).*

[6] T. A. Kass-Hout, Z. Xu, M. Mohebbi, et al., "OpenFDA: an open-source platform for searching and analyzing FDA structured data," *Journal of the American Medical Informatics Association (JAMIA)*, vol. 23, no. 3, pp. 596–600, May 2016. Available: https://open.fda.gov/apis/drug/label/ *(Source citation verified in `SOURCE_REGISTRY["OPENFDA"]`).*

[7] M. R. Mehra, I. Netuka, N. Uriel, J. N. Katz, et al., "Aspirin and Hemocompatibility Events With a Left Ventricular Assist Device in Advanced Heart Failure: The ARIES-HM3 Randomized Clinical Trial," *JAMA*, vol. 330, no. 22, pp. 2171–2181, Dec. 2023. PubMed PMID: `37950897`. Available: https://pubmed.ncbi.nlm.nih.gov/37950897/ *(Verified via live EFetch XML in `aspirin_warfarin_evidence_audit.md`).*

[8] F. H. Sheikh, E. J. Molina, U. P. Jorde, M. P. Byku, et al., "Real-World Adoption and Associated Outcomes of Aspirin Avoidance After HeartMate 3 Implantation: The PRAISE HM3 Study," *Journal of Cardiac Failure*, Oct. 2026. PubMed PMID: `42863594`. Available: https://pubmed.ncbi.nlm.nih.gov/42863594/ *(Verified via live EFetch in `aspirin_warfarin_evidence_audit.md`).*

[9] A. Gomez-Lumbreras, A. G. Tawfik, T. Reese, D. M. Witt, and G. Del Fiol, "A Model for Estimating the Risk of Gastrointestinal Bleeding for Patients on Oral Anticoagulants and Interacting Medications," *Pharmacotherapy*, Nov. 2026. PubMed PMID: `42927649`. Available: https://pubmed.ncbi.nlm.nih.gov/42927649/ *(Verified via live EFetch in `aspirin_warfarin_evidence_audit.md`).*

---

## 2. Databases, Terminology Standards & Pretrained Model Checkpoints

[10] National Center for Biotechnology Information (NCBI), *NCBI Disease Corpus* (`NCBItrainset_corpus.txt`, `NCBIdevelopset_corpus.txt`, `NCBItestset_corpus.txt`), local path `data/dataset/` (`793` abstracts). *(Full Dogan et al. 2014 Journal of Biomedical Informatics citation is NOT stored in workspace files; noted as unverified bibliographic extension).*

[11] World Health Organization (WHO), *ICD-11 International Classification of Diseases 11th Revision (2026-01 MMS API)*. Endpoints: `https://icdaccessmanagement.who.int/connect/token`, `https://id.who.int/icd/release/11/2026-01/mms/search` (`backend/app/services/icd11_service.py`).

[12] U.S. National Library of Medicine (NLM), *RxNorm & RxNav REST API*. Available: https://rxnav.nlm.nih.gov/REST/ (`backend/app/services/rxnorm_service.py`, `SOURCE_REGISTRY["RXNAV"]`).

[13] U.S. National Library of Medicine (NLM), *DailyMed — FDA-Approved Drug Labeling (SPL API v2)*. Available: https://dailymed.nlm.nih.gov/dailymed/services/v2/ (`backend/app/services/pharmacy/dailymed_media_service.py`, `SOURCE_REGISTRY["DAILYMED"]`).

[14] Regenstrief Institute, Inc., *LOINC 2.82 Core Table & Search API* (`data/Loinc_2.82/Loinc_2.82/LoincTableCore/LoincTableCore.csv`, `LoincLicense_5.8.txt`). Endpoint: `https://loinc.regenstrief.org/searchapi/loincs` (`loinc_service.py`).

[15] Aryn AI / HuggingFace Hub, `Aryn/deformable-detr-DocLayNet` object-detection checkpoint (`backend/app/api/routes/pipeline_routes.py` line 289). *(Original Pfitzmann et al. DocLayNet KDD 2022 paper citation is not stored locally in workspace).*

[16] PaddlePaddle / PaddleOCR, *PaddleOCR-VL-1.6 Vision-Language Document Parsing Pipeline* (`PaddleOCRVL(pipeline_version="v1.6")`, `backend/app/ocr/paddleocr_vl_service.py`).

[17] A. Shetty / Kaggle Indian Medicine Dataset (local filename `data/updated_indian_medicine_data.csv`, 253,973 SKUs — original publisher URL/author attribution not stored inside workspace CSV/scripts; flagged in `18`).

[18] S. Mohan and D. Li, *MedMentions Corpus* (local archival README: `data/full/ReadMe.md` — full citation not stored in `ReadMe.md`, currently unintegrated).

# 08 — Complete Testing and Validation Evidence

## 1. Testing Strategy & Audit Distinction
To ensure academic accuracy, execution evidence is strictly separated by **date**, **scope**, **live vs. mocked dependencies**, and **pass/fail honesty**:
1. **Fresh Verified Suite Runs (`2026-12-03`):** Executed directly against the final reorganized repository using `.venv/Scripts/python.exe -m pytest` (`pytest 9.1.1`) and `npx tsc --noEmit`.
2. **Complete Test Collection (`2026-12-03`):** `209` test functions collected across `20` active test files in `backend/tests/` (`pytest_209_collected_tests.txt`, `TST-001`).
3. **Historical Phase Reports (`2026-11-12` to `2026-11-26`):** Archival verification reports (`phase4`–`phase9`) documenting `186/186` passing tests prior to November 27–December 3 feature additions (`pharmacy_store`, `hospital_patient_sharing`, `clinical_hygiene_and_chat_modes`, and workspace monorepo reorganization).

---

## 2. Live Execution Summary Table

| Run ID | Date | Scope / Command | Collected | Passed | Failed | Skipped | Honest Caveat / Scope |
|---|---|---|---:|---:|---:|---:|---|
| **TST-002A** | `2026-12-03` | `tests/test_clinical_hygiene_and_chat_modes.py -v` | 11 | **11** | **0** | 0 | Uses mocked async fake collections (`_FakeCollection`) & real `safety_engine`/NER weights (`test_apollo_profile_and_cardiac_biomarkers_lookup` added & verified) |
| **TST-002B** | `2026-12-03` | `tests/test_pipeline_ocr_route.py -v` | 5 | **5** | **0** | 0 | Tests `/ocr-paddle` auth rejection, empty/corrupted base64 handling, PaddleOCR-VL success, and Tesseract fallback |
| **TST-002C** | `2026-12-03` | `tests/test_medication_safety_and_chatbot.py -v` | 29 | **26** | **3** | 0 | **3 CTD comma-format failures:** `test_drug_disease_therapeutic_indication`, `test_drug_disease_mechanistic_association`, `test_api_drug_disease_endpoint` failed because `normalize_disease_name("Diabetes Mellitus, Type 2")` stripped punctuation (`diabetes mellitus type 2`) while SQLite `ctd_evidence` stores `"diabetes mellitus, type 2"` (and `"acidosis, lactic"`). |
| **TST-003** | `2026-12-03` | `tests/test_pharmacy_store.py tests/test_hospital_patient_sharing.py -q` | 12 | **12** | **0** | 0 | Tests OTC/Rx rules, discontinued SKU auto-rejection (`AUTO_REJECTED`), cross-tenant isolation, order persistence, `/p/:patientSlug` 403 non-hospital guard & consent flow (mocked DB fixtures) |
| **TST-004** | `2026-12-03` | `cd frontend && npx tsc --noEmit` | N/A | **0 errors** | **0** | N/A | TypeScript 5.3.3 compiler clean exit (`tsc_exit=0`) after latest frontend edits |
| **TST-005** | `2026-11-26` | Archival full regression (`phase9_final_system_acceptance_report.md`) | 186 | **186** | **0** | 0 | **Historical snapshot** prior to Nov 27–Dec 3 edits; NOT re-run in full across all 209 tests after the monorepo move (because 3 pre-existing CTD comma-format tests fail today in `test_medication_safety_and_chatbot.py`). |

---

## 3. Detailed Test Cases Verified (`pytest` Evidence Logs)

| Test ID | Module | Test Description | Expected Result | Actual Result (Verified Output) | Status | Evidence ID |
|---|---|---|---|---|---|---|
| `TC-CHM-01` | Normalization / Safety | Lab biomarkers vs. pharmaceutical classification & safety exclusion | Biomarkers excluded from DDI checks | Both unit checks & `MedicationSafetyEngine` exclusions pass | **PASSED** (`2026-12-03`) | `TST-002A` |
| `TC-CHM-02` | Clinical Formatter / DAPT | Citation dedup by `(source, url, pmid)`, DAPT `aspirin+ticagrelor`=`moderate`, compact `NOT_FOUND` | Verdict `moderate`, unique DrugBank/CTD refs, 1 compact `NOT_FOUND` block | All assertions satisfied in `test_formatting_refinements_citations_dapt_severity_and_compact_not_found` | **PASSED** (`2026-12-03`) | `TST-002A` |
| `TC-CHM-03` | Apollo STEMI NER + Chat | Deduplicated OCR, rejects `di`/`weakness`/`and jaw`/`pci` as DISEASE, promotes `Acute Inferior Wall Myocardial Infarction (STEMI)` | All noise excluded; STEMI & 4 active Rx meds extracted | Clean direct response & accurate medication mentions | **PASSED** (`2026-12-03`) | `TST-002A` |
| `TC-CHM-04` | Profile & Cardiac Labs QA | `"What is my blood group, age, and gender"` & `"Show my cardiac biomarker lab results and Troponin I level."` | Shows `Subash Candra`, `26 years`, `Male`, `B Positive`, `Troponin I`, `CK-MB`, `BNP`, `LVEF`; 0 unrelated RAG pills | Returned exact demographics, biomarker readings & 0 `medical_knowledge` pills | **PASSED** (`2026-12-03`) | `TST-002A` |
| `TC-OCR-01..05` | OCR Pipeline Route | Unauthenticated `/ocr-paddle` rejection, empty image, corrupted base64, PaddleOCR-VL success, Tesseract fallback | 401/403 on unauth; safe fallback without crash | All 5 cases in `TestPipelineOCRRoute` passed | **PASSED** (`2026-12-03`) | `TST-002B` |
| `TC-PHM-01..11` | 3D Clinical Pharmacy | OTC auto-approve, Rx matched in active report -> `AUTO_APPROVED` with provenance, unprescribed/discontinued Rx -> `AUTO_REJECTED`, cross-tenant fails closed, prospective DDI warning, order persistence | All rules 0–4 enforced; cross-tenant isolated | `11/11` tests in `test_pharmacy_store.py` passed | **PASSED** (`2026-12-03`) | `TST-003` |
| `TC-HSP-01` | Hospital `/p/:patientSlug` | Unauthenticated (`403`), patient (`403`), unconsented hospital (`403 APPROVAL_REQUIRED`), consented hospital (`200`) + audit logging | Strict fail-closed RBAC & consent enforcement | Passed `1/1` in `test_hospital_patient_sharing.py` | **PASSED** (`2026-12-03`) | `TST-003` |
| `TC-MS-27/28` | CTD Drug–Disease | `check_drug_disease("Metformin", "Diabetes Mellitus, Type 2")` & `"Acidosis, Lactic"` + `/api/v1/medication-safety/drug-disease` | `association_found is True` | **FAILED** (`association_found is False`; disease normalization stripped `,`) | **FAILED** (`2026-12-03`) | `TST-002C` |
| `TC-STD-01..17` | ICD-11, RxNorm, LOINC | Term resolution, candidate plausibility filtering (`short` -> `rejected`), API validation | Expected standard codes or safe rejection | `17` tests collected (`test_icd11`, `test_loinc`, `test_rxnorm`, `test_standardization`, `test_standardization_api`); ran in Phase 9 (`2026-11-26`), **NOT re-run today (`2026-12-03`)** | **Historical Pass / Unverified Today** | `TST-001`, `TST-005` |
| `TC-P4..P9` | Phases 4–9 E2E (18 scenarios + reconciliation + persistence + WF6 + PubMed) | 18 clinical scenarios (Aspirin+Warfarin, Atorvastatin+Grapefruit, Ordinary Asthma vs AERD, CTD gene guard, fail-closed synthetic, cross-tenant, 6-status reconciliation) | All pass (`186/186` in Phase 9) | Passed `186/186` on `2026-11-26` (incl. 1 Neo4j skip handled when daemon offline in Phase 7); **NOT re-run today after `2026-12-03` edits** | **Historical Pass / Unverified Today** | `TST-005`, `TST-006` |

---

## 4. Known Test Gaps & Live Service Checks (`2026-12-03`)
- **Live HTTP Endpoint Smoke Checks (`2026-12-03`):**
  - `GET http://127.0.0.1:8080/health` -> `200 OK`
  - `GET http://127.0.0.1:5173/api/v1/auth/me` -> `401 Unauthorized` (confirming Vite proxy -> FastAPI works without `500` when backend is up).
- **Live MongoDB Verification (`2026-12-03`, `task-21227`):**
  - Queried real patient report `ed9b3891-31ae-4f39-b349-71b955e7cf8b` directly: confirmed Profile & Allergies and Cardiac Biomarker queries extract **Subash Candra, 26 years, Male, B Positive**, **Troponin I 11.2 ng/mL**, **CK-MB 52 ng/mL**, **BNP 210 pg/mL**, **LVEF 42%** with zero hallucinated RAG pills.
- **What Requires Re-Verification if Full Green Build is Claimed:** Fix comma stripping between `normalization.normalize_disease_name` and `ctd_evidence.disease_normalized` lookup, and re-run the entire `209`-test suite so `test_medication_safety_and_chatbot.py` returns to `29/29`.

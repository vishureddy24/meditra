# Key Source Code Excerpts (`IMP-001` to `IMP-016`)

Sanitized source excerpts extracted directly from the `mediTra/` repository on **2026-12-03** so an external assistant can verify core algorithms without repository access. All credentials and environment secrets are excluded.

---

## 1. Disease NER (`backend/app/services/disease_ner_service.py`)

```python
# Model loaded from <repo_root>/ml/medical_ner_final with offline HF flags
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
_id2label = {0: "O", 1: "B-DISEASE", 2: "I-DISEASE"}

# Sliding-window word chunking preserving [CLS]/[SEP] context
def extract_diseases(text: str, max_words_per_chunk: int = 80, word_overlap: int = 20) -> Dict[str, Any]:
    text = _deduplicate_ocr_lines(text)
    ...
    # Minimum token confidence across subwords in span:
    min_conf = min(raw["confidences"]) if raw["confidences"] else 0.0
    clean_ent, ent_type, norm_ent, final_start, final_end = normalize_and_classify(ent_str, text, adj_start, adj_end)
    assertion = detect_clinical_assertion(text, final_start, final_end)
```

- **Clinical Reclassification & Fragment Rejection:** Subword fragments (`"di"`, `"pr"`, `"and jaw"`, `"jaw"`, `"left arm"`), symptoms (`CLINICAL_SYMPTOMS`), and procedures (`CLINICAL_PROCEDURES` including `pci`, `ecg`, `echocardiography`) are reclassified or dropped. Deterministic rules recover high-value diagnoses (`inferior wall stemi`, `I21.19`) and section headers (`Primary Diagnosis:`, `Clinical Diagnosis:`, `ICD-10-CM Code:`).

---

## 2. Multi-Terminology Standardization (`backend/app/services/standardization_service.py`)

```python
# Routing by normalized entity type:
if cleaned_type in ("DISEASE", "DISEASES", "CONDITION"):
    term_res = search_icd11_disease(norm_query)      # WHO ICD-11 2026-01 MMS OAuth2
elif cleaned_type in ("MEDICINE", "MEDICATION", "DRUG", "PRESCRIPTION"):
    term_res = search_rxnorm_medicine(norm_query)    # NLM RxNav rxcui.json + approximateTerm.json
elif cleaned_type in ("LAB_TEST", "LAB_RESULT", "LAB", "TEST", "OBSERVATION"):
    term_res = search_loinc_lab_test(norm_query)     # Local LOINC 2.82 dict + Regenstrief Search API

# Candidate plausibility gate rejects spurious matches (e.g. "short" -> LD27.6Z Lipodystrophy)
if term_res.get("match_status") in ("matched", "ambiguous"):
    is_valid = validate_candidate_match(query=norm_query, system=term_res.get("system", ""),
                                        code=term_res.get("code"), display=term_res.get("display"))
```

---

## 3. Dual-Layer Neo4j Graph & Fail-Closed Persistence (`backend/app/database/neo4j_connection.py`, `backend/app/services/medication_safety/persistence.py`)

```cypher
// Tenant-scoped Patient & MedicalReport nodes vs. shared concept nodes
MERGE (p:Patient {id: $patient_id, owner_user_id: $owner_id})
// Concept-level nodes have ZERO owner_user_id property:
// (:Disease {system: 'ICD-11', code}), (:Medicine {system: 'RxNorm', code}),
// (:Interaction {interaction_id}), (:InteractionEvidence {evidence_id})
// (:Patient)-[:HAS_ANALYSIS]->(:PatientInteractionAnalysis {analysis_id, owner_user_id, patient_id})
```

Fail-closed production write guard in `persistence.py`:
- Rejects any payload lacking `evaluation_context == "AUTHENTICATED_PATIENT"` (`FAIL_CLOSED_NO_EVALUATION_CONTEXT` / `FAIL_CLOSED_SYNTHETIC_CONTEXT`), containing `synthetic_exposures`, or carrying disallowed owners (`n8n_pipeline_agent`, `mock_owner`, `test_owner`, `system`, `anonymous`).
- Uses deterministic snapshot-anchored SHA-256 `analysis_id` (`TENANT:{owner}:{patient}:SNAPSHOT:{anchor}:MEDS[...]:FOODS[...]:DISEASES[...]`) and `$setOnInsert` + `$push verification_history` immutable evidence versioning.

---

## 4. Medication Safety Engine (`backend/app/services/medication_safety/safety_engine.py`, `ddi_service.py`)

```python
# O(1) SQLite DrugBank 6.0 lookup + Biomarker Exclusion + Auxiliary TF-IDF+LogReg Classifier
if is_lab_biomarker(drug_a) or is_lab_biomarker(drug_b):
    return DDIResult(..., match_status="non_pharmaceutical_biomarker", interaction_detected=False)
```

Three-tier validation model (`evidence_source_service.py`):
- `source_record_status` (`VERIFIED` | `NOT_FOUND` | `UNSUPPORTED`)
- `clinical_evidence_status` (`VERIFIED` | `REVIEW_REQUIRED` | `INSUFFICIENT_EVIDENCE` | `CONFLICTING_EVIDENCE` | `OUTDATED` | `NOT_FOUND`)
- `patient_specific_validation_status` (`CURRENTLY_PRESCRIBED` | `PATIENT_REPORTED` | `HISTORICAL` | `DISCONTINUED` | `PROPOSED` | `UNCERTAIN` | `NOT_EVALUATED`)
- Explicitly decouples `clinical_severity` (`major`, `moderate`, `minor`, `unknown`) from `evidence_quality` (`HIGH`, `MODERATE`, `LOW`, `INSUFFICIENT`).

---

## 5. Two-Mode Evidence-First Chatbot & Safety Layer (`backend/app/services/chat_service.py`, `safety_layer.py`, `patient_context_service.py`)

- `classify_question_intent(question)` routes queries cleanly between:
  1. **Direct Question Mode (`_is_direct_record_query`):** Concise record sections (`Active Medications`, `Verified Medical Conditions`, `Reported Symptoms`, `Recent Lab Values`, `Patient Profile & Allergies`) without triggering a 7-section interaction matrix or attaching unrelated RAG pills.
  2. **Verification Mode (`needs_medication_safety=True`):** In-memory `safety_engine` screening (never writes synthetic/prospective queries to DB) + deterministic **7-part clinical response**: Summary Verdict, Patient Exposure & Reconciliation Context, Severity vs. Evidence Quality Matrix, Pharmacological Mechanism, Verified Citations, Validation Semantics Disclosure (*NOT_FOUND != safe*), and Actionable Guidance.
- `enforce_healthcare_safety()`: Prepends 911 emergency warning on red-flag symptoms, blocks autonomous dosage changes, and appends mandatory non-diagnostic disclaimer.

---

## 6. 3D Clinical Pharmacy Dispensing Rules (`backend/app/services/pharmacy/dispensing_service.py`)

- **Rule 0:** Discontinued items (`is_discontinued == True` in 253,973-SKU Indian retail catalog) -> `AUTO_REJECTED` with generic-equivalent advisory.
- **Rule 1:** OTC items (`requires_prescription == False`) -> `AUTO_APPROVED`.
- **Rule 2:** Rx items matched via normalized active salts (`_expand_medication_keys`) against `CURRENTLY_PRESCRIBED` records -> `AUTO_APPROVED` with report provenance.
- **Rule 3:** Unprescribed, `HISTORICAL`, or `DISCONTINUED` Rx items -> `AUTO_REJECTED` requiring doctor prescription.
- **Rule 4:** Prospective `MedicationSafetyEngine` DDI & Drug-Disease screening attached to cart response.

---

## 7. Hospital-Only Patient Profile Access (`/p/:patientSlug`, `patient_share_routes.py`, `middleware.py`)

- `require_verified_hospital_personnel` restricts `GET /api/v1/hospital/patients/{patient_slug}` strictly to `role in {"hospital_admin", "hospital_management", "clinician"}` (`HTTP 403` for patients and unauthenticated visitors).
- Even for verified hospital staff, patient consent (`authorized_hospitals`, `authorized_clinicians`, or approved `hospital_patient_access` grant) is mandatory; otherwise returns `HTTP 403` (`status: "APPROVAL_REQUIRED"`), and every access/denial is recorded in `clinical_access_audit`.

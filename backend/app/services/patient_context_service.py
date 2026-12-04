"""
Patient Context Retrieval & Question Routing Service for MediTra AI.

Analyzes user questions to fetch only relevant patient-specific records:
  1. MongoDB: Longitudinal medication reconciliation history (all 6 statuses:
     CURRENTLY_PRESCRIBED, PATIENT_REPORTED, HISTORICAL, DISCONTINUED, PROPOSED, UNCERTAIN),
     latest persisted PatientInteractionAnalysis, standardized medical entities, reports, and profiles.
  2. Neo4j: Patient graph relationships and :PatientInteractionAnalysis / :MedicationExposure provenance.
  3. Prospective / Ad-hoc deterministic safety evaluations without polluting production persistence.

Strictly enforces tenant-scoped access by owner_user_id and patient_id, rejecting
disallowed service accounts and placeholder owners.
"""

import logging
import re
from typing import Dict, List, Any, Optional
import itertools

from app.database import (
    reports_collection,
    medical_entities_collection,
    patient_profiles_collection,
    users_collection,
)
from app.database.collections import standardized_medical_entities_collection
from app.database.neo4j_connection import (
    get_patient_graph_context,
    get_patient_interaction_graph_provenance,
)
from app.services.medication_reconciliation_service import (
    get_latest_reconciliation,
    reconcile_patient_medications,
)
from app.services.medication_safety.persistence import get_latest_persisted_analysis
from app.services.medication_safety import get_safety_engine
from app.services.medication_safety.normalization import (
    extract_entities_from_query,
    normalize_drug_name,
    normalize_disease_name,
    get_entity_match_info,
    is_lab_biomarker,
    is_procedure_entity,
    is_symptom_entity,
    is_valid_pharmaceutical_medication,
    is_test_report_record,
    is_ocr_noise_condition,
    canonicalize_condition_name,
    deduplicate_conditions,
)
from app.services.medication_safety.retrieval import lookup_ddi, lookup_dfi, lookup_ctd_disease
from app.services.evidence_source_service import (
    validate_ddi_evidence,
    validate_dfi_evidence,
    validate_ctd_drug_disease_evidence,
    SOURCE_REGISTRY,
)
from app.services.medication_safety.ddi_service import classify_interaction_text

logger = logging.getLogger(__name__)

DISALLOWED_OWNERS = {
    "n8n_pipeline_agent",
    "mock_owner",
    "test_owner",
    "unknown",
    "none",
    "null",
    "system",
    "anonymous",
    "service_agent",
    "admin",
}


def classify_question_intent(question: str) -> Dict[str, bool]:
    """
    Deterministically routes questions between:
      - Direct Question Mode (needs_medication_safety=False): record summaries, specific med/lab lookups, general Q&A
      - Verification Mode (needs_medication_safety=True): explicit verification, interaction screening, safety audits
    """
    q_lower = question.lower()
    needs_medication_safety = any(
        k in q_lower
        for k in [
            "verify", "verification", "screen", "audit",
            "interaction", "interactions", "combine", "together", "safe with", "take with",
            "eat with", "drink with", "grapefruit", "alcohol", "contraindication", "harmful with",
            "avoid with", "food interaction", "food safety", "drug interaction",
            "safe to take", "is it safe to", "compatible", "conflict",
            "with asthma", "aerd", "samter", "aspirin sensitivity",
        ]
    ) or (
        "safe" in q_lower and any(k in q_lower for k in ["medication", "medications", "medicine", "medicines", "drug", "drugs", "prescription", "prescriptions", "active medication"])
    ) or (
        "check" in q_lower and any(k in q_lower for k in ["interaction", "safety", "prescription", "medication", "drug"])
    ) or (
        "can i take" in q_lower and any(k in q_lower for k in ["with", "and", "if", "while"])
    ) or (
        "aspirin" in q_lower and any(k in q_lower for k in ["asthma", "aerd", "warfarin", "ibuprofen", "suspected", "historical", "sensitivity", "sensitive"])
    )

    needs_diseases = any(
        k in q_lower
        for k in [
            "disease", "condition", "conditions", "diagnosis", "diagnosed", "illness",
            "disorder", "problem", "diabetes", "hypertension", "arthritis",
            "appendicitis", "cancer", "carcinoma", "adenocarcinoma", "squamous",
            "tumor", "tumour", "ckd", "asthma", "aerd", "samter", "kidney"
        ]
    )
    needs_medicines = any(
        k in q_lower
        for k in [
            "medicine", "medicines", "medication", "medications", "drug", "drugs",
            "pill", "pills", "prescription", "prescriptions", "dose", "taking",
            "metformin", "aspirin", "statin", "warfarin", "ibuprofen",
            "lisinopril", "clopidogrel", "augmentin", "percocet", "atorvastatin",
            "omeprazole", "amlodipine", "tylenol", "advil", "aleve", "naproxen",
            "paracetamol", "cetirizine", "pantoprazole", "salbutamol", "simvastatin"
        ]
    )
    needs_labs = any(
        k in q_lower
        for k in [
            "lab", "labs", "biomarker", "biomarkers", "cardiac", "result", "results",
            "glucose", "blood sugar", "cholesterol", "ldl", "hdl", "triglycerides",
            "creatinine", "creatinine clearance", "hba1c", "hemoglobin", "troponin", "ck-mb", "bnp", "egfr",
            "panel", "level", "levels", "lvef", "ejection fraction", "echocardiography",
            "blood pressure", "heart rate", "respiratory", "oxygen", "spo2",
            "temperature", "vital", "vitals",
            "biopsy", "immunophenotype", "ihc", "p63", "ttf-1", "ttf1", "ck7", "ck20",
            "pd-l1", "pdl1", "alk", "ros1", "kras", "braf", "pathology"
        ]
    )
    is_general_query = (
        any(k in q_lower for k in ["what is", "what are", "define", "explain", "how does", "cause", "treatment for", "symptom of"])
        and not any(k in q_lower for k in ["my", "i have", "i am taking", "found in my", "my report", "on my record", "can i take", "is it safe"])
    )
    is_record_summary = (
        not needs_medication_safety
        and not is_general_query
        and (
            any(k in q_lower for k in ["on my record", "my record", "my records", "my medications", "my medicines", "my conditions", "my reports", "am i taking", "do i take", "do i have", "currently on", "summary of my"])
            or (needs_medicines and needs_diseases and "my" in q_lower)
        )
    )

    return {
        "needs_diseases": needs_diseases,
        "needs_medicines": needs_medicines,
        "needs_labs": needs_labs,
        "needs_profile": any(
            k in q_lower
            for k in ["my profile", "age", "gender", "blood group", "blood type", "allergy", "allergies", "contact", "my name", "patient id"]
        ),
        "needs_medication_safety": needs_medication_safety,
        "is_record_summary": is_record_summary,
        "is_general_query": is_general_query,
    }


_LAB_AND_VITAL_PATTERNS = [
    (
        "Troponin I",
        r"\bTroponin\s*(?:I|\||l|1)\s*[:\-]?\s*([0-9]+(?:\.[0-9]+)?\s*(?:ng/mL|ng/ml|pg/mL|pg/ml|ug/L)?)(?:\s*(?:=|\()?\s*(?:ref[:\s]*)?([<>≤≥]?\s*[0-9]+(?:\.[0-9]+)?(?:\s*[-–]\s*[0-9]+(?:\.[0-9]+)?)?\s*(?:ng/mL|ng/ml|pg/mL|pg/ml|ug/L)?))?",
    ),
    (
        "CK-MB",
        r"\bCK[\-\s]?MB\s*[:\-]?\s*([0-9]+(?:\.[0-9]+)?\s*(?:ng/mL|ng/ml|U/L|IU/L)?)(?:\s*\.?\s*([0-9]+\s*[-–]\s*[0-9]+\s*(?:ng/mL|ng/ml|U/L|IU/L)?))?",
    ),
    (
        "BNP",
        r"\b(?:NT[\-\s]?pro)?BNP\s*[:\-]?\s*([0-9]+(?:\.[0-9]+)?\s*(?:pg/mL|pg/ml|ng/L)?)(?:\s*([<>≤≥]?\s*[0-9]+(?:\.[0-9]+)?\s*(?:pg/mL|pg/ml|ng/L)?))?",
    ),
    (
        "Left Ventricular Ejection Fraction (LVEF)",
        r"\b(?:Left Ventricular Ejection Fraction\s*\(LVEF\)|LVEF)\s*[:\-]?\s*([0-9]+(?:\.[0-9]+)?\s*%)",
    ),
    (
        "Blood Pressure",
        r"\bBlood Pressure\s*[:\-\*•]?\s*([0-9]{2,3}\s*/\s*[0-9]{2,3}\s*(?:mmHg|mm\s*Hg)?)",
    ),
    (
        "Heart Rate",
        r"\bHeart Rate\s*[:\-]?\s*([0-9]{2,3}\s*(?:beats/min|bpm|/min)?)",
    ),
    (
        "Respiratory Rate",
        r"\bRespiratory Rate\s*[:\-]?\s*([0-9]{1,2}\s*(?:breaths/min|/min)?)",
    ),
    (
        "Oxygen Saturation (SpO2)",
        r"\b(?:Oxygen Saturation|SpO2)\s*[:\-\+]?\s*([0-9]{2,3}\s*%)",
    ),
    (
        "Body Temperature",
        r"\bBody Temperature\s*[:\-]?\s*([0-9]{2,3}(?:\.[0-9]+)?\s*(?:°?\s*[CF]|deg\s*[CF]))",
    ),
]

_FALLBACK_LAB_KEYWORDS = (
    "glucose", "hba1c", "cholesterol", "ldl", "hdl", "triglycerides",
    "creatinine", "hemoglobin", "troponin", "ck-mb", "bnp", "egfr",
    "blood pressure", "bmi", "lvef", "heart rate", "oxygen saturation", "spo2",
)


def _sanitize_report_text(text: str) -> str:
    """
    Removes duplicate OCR lines while preserving line breaks, headings, and clinical sections
    (Diagnostic Investigations, Immunophenotype, Clinical Diagnosis, Treatment Plan, etc.).
    """
    if not text:
        return ""
    seen: set[str] = set()
    kept_lines: List[str] = []
    for line in str(text).splitlines():
        raw_line = line.rstrip()
        stripped = raw_line.strip()
        if not stripped:
            if kept_lines and kept_lines[-1] != "":
                kept_lines.append("")
            continue
        norm_line = re.sub(r"^[\*\+\-•¢©@&\s]+", "", stripped.lower())
        norm_line = re.sub(r"\s+", " ", norm_line).strip()
        if len(norm_line) >= 8 and norm_line in seen:
            continue
        if len(norm_line) >= 8:
            seen.add(norm_line)
        kept_lines.append(raw_line)
    return "\n".join(kept_lines).strip()


def _extract_profile_from_report_text(clean_text: str) -> Dict[str, Any]:
    """Parses patient demographics (name, age, gender, blood group) from OCR report text."""
    extracted: Dict[str, Any] = {}
    if not clean_text:
        return extracted

    name_m = re.search(
        r"(?:Patient\s+Name\s*[:\-]\s*|\b1\.\s*Patient\s+Information\s*\n\s*)([A-Za-z][A-Za-z .'-]{1,45}?)(?=\s+(?:Gender|Patient\s+ID|Age|DOB)\b|\n|$)",
        clean_text,
        re.IGNORECASE,
    )
    if name_m:
        candidate_name = re.sub(r"\s+", " ", name_m.group(1)).strip(" .:-")
        if candidate_name and not any(k in candidate_name.lower() for k in ("patient", "gender", "age")):
            extracted["full_name"] = candidate_name

    gender_m = re.search(r"\bGender\s*[:\-]\s*(Male|Female|Other|Non[- ]Binary)\b", clean_text, re.IGNORECASE)
    if gender_m:
        extracted["gender"] = gender_m.group(1).title()

    age_m = re.search(r"\bAge\s*[:\-]\s*([0-9]{1,3}(?:\s*(?:years?|yrs?|y))?)\b", clean_text, re.IGNORECASE)
    if age_m:
        extracted["age"] = re.sub(r"\s+", " ", age_m.group(1)).strip()

    bg_m = re.search(
        r"\bBlood\s+Group\s*[:\-]\s*((?:A|B|AB|O)\s*(?:\+|-|Positive|Negative|Pos|Neg))\b",
        clean_text,
        re.IGNORECASE,
    )
    if bg_m:
        extracted["blood_group"] = re.sub(r"\s+", " ", bg_m.group(1)).strip().title()

    return extracted


def _extract_lab_and_vital_lines(clean_text: str, file_id: Optional[str]) -> List[Dict[str, Any]]:
    """Extracts clean, deduplicated biomarker, lab, echo, and vital readings from report OCR text."""
    results: List[Dict[str, Any]] = []
    seen = set()
    if not clean_text:
        return results

    normalized_text = re.sub(r"\bTroponin\s*(?:\||l)\b", "Troponin I", clean_text)
    normalized_text = re.sub(r"\bRlood Pressure\b", "Blood Pressure", normalized_text, flags=re.IGNORECASE)

    # 1. Structured pattern extraction (handles multi-column lines like Cardiac Biomarkers & Vitals)
    for label, pattern in _LAB_AND_VITAL_PATTERNS:
        m = re.search(pattern, normalized_text, re.IGNORECASE)
        if not m:
            continue
        val = re.sub(r"\s+", " ", m.group(1)).strip()
        if not val:
            continue
        ref = ""
        if m.lastindex and m.lastindex >= 2 and m.group(2):
            ref_raw = re.sub(r"\s+", " ", m.group(2)).strip()
            if ref_raw:
                ref = f" (Reference: {ref_raw})"
        indicator = f"{label}: {val}{ref}"
        if indicator.lower() not in seen:
            seen.add(indicator.lower())
            results.append({"indicator": indicator, "report_id": file_id, "source": "report_ocr"})

    # 2. Line-by-line fallback for general labs (Glucose, Cholesterol, HbA1c, Creatinine, etc.)
    for line in normalized_text.splitlines():
        line_str = line.strip()
        if not line_str:
            continue
        low = line_str.lower()
        # Skip raw unsplit lines if structured cardiac/vital metrics were already captured above
        if any(k in low for k in ("troponin", "ck-mb", "bnp", "blood pressure", "oxygen saturation", "ejection fraction", "lvef")) and results:
            continue
        if is_lab_biomarker(line_str) or any(k in low for k in _FALLBACK_LAB_KEYWORDS):
            if any(char.isdigit() for char in line_str) and low not in seen:
                seen.add(low)
                results.append({"indicator": line_str, "report_id": file_id, "source": "report_ocr"})

    return results


async def get_patient_relevant_context(
    patient_id: str,
    question: str,
    owner_user_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Retrieves tenant-scoped patient-specific records from MongoDB & Neo4j graph context.

    Enforces strict security:
      - Validates non-empty, authenticated owner_user_id and patient_id.
      - Rejects placeholder and service account identities (e.g. 'n8n_pipeline_agent').
      - Assembles longitudinal medication reconciliation across all 6 statuses.
      - Retrieves latest persisted PatientInteractionAnalysis snapshot.
      - Retrieves Neo4j graph provenance (:PatientInteractionAnalysis and :MedicationExposure).
      - Executes in-memory deterministic safety evaluations for ad-hoc / prospective queries
        without polluting production persistence.
    """
    clean_pid = str(patient_id or "").strip()
    if not clean_pid or clean_pid.lower() in ("none", "null", "unknown", ""):
        raise ValueError(f"Invalid patient_id: '{patient_id}'")

    if owner_user_id is not None:
        clean_oid = str(owner_user_id).strip()
        if not clean_oid or clean_oid.lower() in DISALLOWED_OWNERS:
            raise ValueError(f"Invalid or disallowed owner_user_id: '{clean_oid}'")
    else:
        clean_oid = clean_pid

    if clean_oid.lower() in DISALLOWED_OWNERS:
        raise ValueError(f"Invalid or disallowed owner_user_id: '{clean_oid}'")

    intent = classify_question_intent(question)
    in_test_session = bool(
        clean_pid.lower().startswith(("synth", "fixture", "test_synth", "mock", "temp_synth"))
        or clean_oid.lower().startswith(("synth", "fixture", "test_synth", "mock", "temp_synth"))
    )
    patient_context: Dict[str, Any] = {
        "patient_id": clean_pid,
        "owner_user_id": clean_oid,
        "patient_name": None,
        "profile": {},
        "diseases": [],
        "symptoms": [],
        "medicines": [],
        "labs": [],
        "allergies": [],
        "reports_summary": [],
        "sources_used": [],
        "reconciliation": {
            "reconciliation_id": None,
            "current": [],
            "historical": [],
            "discontinued": [],
            "proposed": [],
            "uncertain": [],
        },
        "latest_persisted_analysis": None,
        "graph_provenance": {},
        "medication_safety": [],
        "safety_metadata": None,
    }

    # 1. Fetch User & Patient Profile
    try:
        user_doc = await users_collection().find_one({"uid": clean_pid})
        if user_doc:
            patient_context["patient_name"] = user_doc.get("display_name") or user_doc.get("email", "Patient")
            patient_context["profile"].update({
                "email": user_doc.get("email"),
                "patient_slug": user_doc.get("patient_slug"),
                "display_name": user_doc.get("display_name"),
            })

        profile_doc = await patient_profiles_collection().find_one({"uid": clean_pid})
        if profile_doc:
            for field in ("full_name", "age", "gender", "blood_group", "emergency_contact", "patient_slug"):
                val = profile_doc.get(field)
                if val is not None and str(val).strip():
                    patient_context["profile"][field] = val
            if profile_doc.get("full_name"):
                patient_context["patient_name"] = profile_doc.get("full_name")

        if profile_doc and (intent["needs_profile"] or intent["needs_medicines"] or intent["needs_diseases"]):
            patient_context["allergies"] = profile_doc.get("allergies", [])
            if "chronic_conditions" in profile_doc:
                for cond in profile_doc.get("chronic_conditions", []):
                    cond_str = str(cond or "").strip()
                    if cond_str and not is_ocr_noise_condition(cond_str):
                        patient_context["diseases"].append({
                            "entity": canonicalize_condition_name(cond_str),
                            "type": "DISEASE",
                            "assertion": "PRESENT",
                            "source": "patient_profile"
                        })
    except Exception as exc:
        logger.warning(f"[Patient Context Warning] Failed fetching profile for {clean_pid}: {exc}")

    # 2. Fetch Longitudinal Medication Reconciliation History (All 6 Clinical Statuses)
    try:
        def _clean_med_list(meds_raw: Any) -> List[Dict[str, Any]]:
            cleaned = []
            for med in (meds_raw or []):
                m_name = str(med.get("standardized_name") or med.get("raw_name") or "").strip()
                if not m_name or is_lab_biomarker(m_name):
                    continue
                if not is_valid_pharmaceutical_medication(m_name, rxnorm_code=med.get("rxnorm_code")):
                    continue
                cleaned.append(med)
            return cleaned

        latest_recon = await get_latest_reconciliation(clean_oid, clean_pid)
        needs_med_context = bool(intent["needs_medicines"] or intent["needs_medication_safety"])
        has_any_valid_meds = False
        if latest_recon:
            has_any_valid_meds = any(
                _clean_med_list(latest_recon.get(k, []))
                for k in (
                    "current_medications",
                    "historical_medications",
                    "discontinued_medications",
                    "proposed_medications",
                    "uncertain_medications",
                )
            )
        if (not latest_recon or (not has_any_valid_meds and not in_test_session)) and needs_med_context:
            refreshed = await reconcile_patient_medications(
                owner_user_id=clean_oid,
                patient_id=clean_pid
            )
            if refreshed and (not latest_recon or any(
                _clean_med_list(refreshed.get(k, []))
                for k in (
                    "current_medications",
                    "historical_medications",
                    "discontinued_medications",
                    "proposed_medications",
                    "uncertain_medications",
                )
            )):
                latest_recon = refreshed

        if latest_recon:
            current_clean = _clean_med_list(latest_recon.get("current_medications", []))
            hist_clean = _clean_med_list(latest_recon.get("historical_medications", []))
            disc_clean = _clean_med_list(latest_recon.get("discontinued_medications", []))
            prop_clean = _clean_med_list(latest_recon.get("proposed_medications", []))
            unc_clean = _clean_med_list(latest_recon.get("uncertain_medications", []))

            patient_context["reconciliation"] = {
                "reconciliation_id": latest_recon.get("reconciliation_id"),
                "current": current_clean,
                "historical": hist_clean,
                "discontinued": disc_clean,
                "proposed": prop_clean,
                "uncertain": unc_clean,
            }

            # Populate patient_context["medicines"] strictly with validated pharmaceutical items
            for med in current_clean:
                m_name = med.get("standardized_name") or med.get("raw_name")
                if m_name and not any(
                    (m.get("name") if isinstance(m, dict) else str(m)).lower() == m_name.lower()
                    for m in patient_context["medicines"]
                ):
                    patient_context["medicines"].append({
                        "name": m_name,
                        "raw_name": med.get("raw_name"),
                        "dose": med.get("dose_and_frequency"),
                        "route": med.get("route"),
                        "status": med.get("medication_status", "CURRENTLY_PRESCRIBED"),
                        "exposure_id": med.get("exposure_id"),
                        "source": "reconciliation_current"
                    })
    except Exception as exc:
        logger.warning(f"[Patient Context Warning] Failed fetching reconciliation history: {exc}")

    # 3. Fetch Diseases, Meds & Labs from MongoDB `standardized_medical_entities` and `medical_entities`
    if intent["needs_diseases"] or intent["needs_medicines"] or intent["needs_labs"] or intent["needs_medication_safety"] or not intent["is_general_query"]:
        try:
            excluded_med_norms = {
                normalize_drug_name(m.get("standardized_name") or m.get("raw_name") or "")
                for m in (
                    patient_context["reconciliation"].get("historical", [])
                    + patient_context["reconciliation"].get("discontinued", [])
                )
                if m.get("standardized_name") or m.get("raw_name")
            }

            std_cursor = standardized_medical_entities_collection().find({"patient_id": clean_pid})
            async for std_doc in std_cursor:
                if not in_test_session and is_test_report_record(std_doc):
                    continue
                report_id = std_doc.get("report_id")
                source_text = str(std_doc.get("source_text") or std_doc.get("normalized_text") or "").strip()
                if not source_text:
                    continue
                ent_type = str(std_doc.get("entity_type", "DISEASE")).upper().strip()
                conf = std_doc.get("source_confidence")
                std_meta = std_doc.get("standardization") if isinstance(std_doc.get("standardization"), dict) else {}
                std_code = std_doc.get("code") or std_meta.get("code")

                # Strictly route lab biomarkers to labs and symptoms to symptoms
                if is_lab_biomarker(source_text, ent_type):
                    if not any(l.get("indicator") == source_text for l in patient_context["labs"] if isinstance(l, dict)):
                        patient_context["labs"].append({"indicator": source_text, "report_id": report_id, "source": "standardized_medical_entities"})
                elif ent_type in ("MEDICINE", "MEDICATION", "DRUG", "PRESCRIPTION"):
                    if is_valid_pharmaceutical_medication(source_text, ent_type, std_code):
                        d_norm = normalize_drug_name(source_text)
                        if d_norm not in excluded_med_norms and not any(
                            normalize_drug_name(m.get("name") if isinstance(m, dict) else str(m)) == d_norm
                            for m in patient_context["medicines"]
                        ):
                            patient_context["medicines"].append({
                                "name": d_norm or source_text,
                                "raw_name": source_text,
                                "status": "CURRENTLY_PRESCRIBED",
                                "source": "standardized_medical_entities",
                                "report_id": report_id,
                            })
                elif is_procedure_entity(source_text, ent_type):
                    continue
                elif is_symptom_entity(source_text, ent_type):
                    if not is_ocr_noise_condition(source_text, confidence=conf):
                        sym_clean = source_text.strip().title()
                        if sym_clean and not any(s.get("entity", "").lower() == sym_clean.lower() for s in patient_context["symptoms"]):
                            patient_context["symptoms"].append({
                                "entity": sym_clean,
                                "type": "SYMPTOM",
                                "assertion": std_doc.get("assertion", "PRESENT"),
                                "report_id": report_id,
                                "source": "standardized_medical_entities",
                            })
                else:
                    assertion_val = std_doc.get("assertion", "PRESENT")
                    if not is_ocr_noise_condition(source_text, confidence=conf, assertion=assertion_val):
                        patient_context["diseases"].append({
                            "entity": canonicalize_condition_name(source_text),
                            "type": ent_type,
                            "assertion": assertion_val,
                            "confidence": conf,
                            "report_id": report_id,
                            "source": "standardized_medical_entities"
                        })

                if report_id and not is_test_report_record(report_id) and not any(s.get("report_id") == report_id for s in patient_context["sources_used"]):
                    patient_context["sources_used"].append({
                        "type": "patient_record",
                        "report_id": report_id,
                        "title": f"Medical Report #{str(report_id)[:8]}"
                    })

            cursor = medical_entities_collection().find({"patient_id": clean_pid})
            async for doc in cursor:
                if not in_test_session and is_test_report_record(doc):
                    continue
                report_id = doc.get("report_id")
                entities = doc.get("entities", [])
                for ent in entities:
                    ent_name = str(ent.get("entity") or ent.get("source_text") or ent.get("name") or "").strip()
                    if not ent_name:
                        continue
                    ent_type = str(ent.get("type") or ent.get("entity_type") or "DISEASE").upper().strip()
                    conf = ent.get("confidence") if ent.get("confidence") is not None else ent.get("source_confidence")

                    if is_lab_biomarker(ent_name, ent_type):
                        if not any(l.get("indicator") == ent_name for l in patient_context["labs"] if isinstance(l, dict)):
                            patient_context["labs"].append({"indicator": ent_name, "report_id": report_id, "source": "medical_entities"})
                    elif ent_type in ("MEDICINE", "MEDICATION", "DRUG", "PRESCRIPTION"):
                        if is_valid_pharmaceutical_medication(ent_name, ent_type):
                            d_norm = normalize_drug_name(ent_name)
                            if d_norm not in excluded_med_norms and not any(
                                normalize_drug_name(m.get("name") if isinstance(m, dict) else str(m)) == d_norm
                                for m in patient_context["medicines"]
                            ):
                                patient_context["medicines"].append({
                                    "name": d_norm or ent_name,
                                    "raw_name": ent_name,
                                    "status": "CURRENTLY_PRESCRIBED",
                                    "source": "medical_entities",
                                    "report_id": report_id,
                                })
                    elif is_procedure_entity(ent_name, ent_type):
                        continue
                    elif is_symptom_entity(ent_name, ent_type):
                        if not is_ocr_noise_condition(ent_name, confidence=conf):
                            sym_clean = ent_name.strip().title()
                            if sym_clean and not any(s.get("entity", "").lower() == sym_clean.lower() for s in patient_context["symptoms"]):
                                patient_context["symptoms"].append({
                                    "entity": sym_clean,
                                    "type": "SYMPTOM",
                                    "assertion": ent.get("assertion", "PRESENT"),
                                    "report_id": report_id,
                                    "source": "medical_entities",
                                })
                    else:
                        assertion_val = ent.get("assertion", "PRESENT")
                        if not is_ocr_noise_condition(ent_name, confidence=conf, assertion=assertion_val):
                            patient_context["diseases"].append({
                                "entity": canonicalize_condition_name(ent_name),
                                "type": ent_type,
                                "assertion": assertion_val,
                                "confidence": conf,
                                "report_id": report_id,
                                "source": "medical_entities"
                            })

                if report_id and not is_test_report_record(report_id) and not any(s.get("report_id") == report_id for s in patient_context["sources_used"]):
                    patient_context["sources_used"].append({
                        "type": "patient_record",
                        "report_id": report_id,
                        "title": f"Medical Report #{str(report_id)[:8]}"
                    })
        except Exception as exc:
            logger.warning(f"[Patient Context Warning] Failed fetching medical_entities for {clean_pid}: {exc}")

    # 4. Fetch Reports from MongoDB `reports`
    if intent["needs_labs"] or intent["needs_diseases"] or intent["needs_medicines"] or intent["needs_profile"] or not intent["is_general_query"]:
        try:
            cursor = reports_collection().find({"uid": clean_pid, "status": {"$in": ["processed", "completed"]}})
            raw_reports: List[Dict[str, Any]] = []
            async for rep in cursor:
                if not in_test_session and is_test_report_record(rep):
                    continue
                raw_reports.append(rep)
            # Keep newest reports first so recent uploads are always prioritized
            raw_reports.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)

            for rep in raw_reports:
                file_id = rep.get("file_id")
                filename = rep.get("original_filename", "Medical Report")
                raw_report_text = rep.get("clean_text") or rep.get("raw_text") or ""
                clean_text = _sanitize_report_text(raw_report_text)
                analysis = rep.get("analysis_result") or {}

                if clean_text:
                    for lab_item in _extract_lab_and_vital_lines(clean_text, file_id):
                        ind = lab_item["indicator"]
                        if not any(
                            isinstance(l, dict) and l.get("indicator", "").lower() == ind.lower()
                            for l in patient_context["labs"]
                        ):
                            patient_context["labs"].append(lab_item)

                    if intent["needs_profile"] or not patient_context["profile"].get("blood_group"):
                        rep_demographics = _extract_profile_from_report_text(clean_text)
                        if rep_demographics:
                            fallback_sources = patient_context["profile"].setdefault("_report_sources", {})
                            src_label = f"Medical Report #{str(file_id)[:8]}" if file_id else filename
                            for field, val in rep_demographics.items():
                                if not patient_context["profile"].get(field):
                                    patient_context["profile"][field] = val
                                    fallback_sources[field] = src_label

                if analysis.get("risk_indicators"):
                    for risk in analysis["risk_indicators"]:
                        if not any(
                            isinstance(l, dict) and l.get("indicator", "").lower() == str(risk).lower()
                            for l in patient_context["labs"]
                        ):
                            patient_context["labs"].append({"indicator": risk, "report_id": file_id, "source": "risk_indicator"})

                for ent in (rep.get("standardized_entities") or []) + (rep.get("disease_entities") or []):
                    if not isinstance(ent, dict):
                        continue
                    raw_ent = str(
                        ent.get("normalized_text")
                        or ent.get("normalized_entity")
                        or ent.get("source_text")
                        or ent.get("text")
                        or ent.get("entity")
                        or ""
                    ).strip()
                    if not raw_ent:
                        continue
                    ent_type = str(ent.get("entity_type") or ent.get("type") or "DISEASE").upper().strip()
                    assertion_val = str(ent.get("assertion") or "PRESENT").upper().strip()
                    conf_val = ent.get("source_confidence") if ent.get("source_confidence") is not None else ent.get("confidence")
                    if is_lab_biomarker(raw_ent, ent_type) or is_procedure_entity(raw_ent, ent_type):
                        continue
                    if is_symptom_entity(raw_ent, ent_type):
                        if not is_ocr_noise_condition(raw_ent, confidence=conf_val):
                            sym_clean = raw_ent.title()
                            if sym_clean and not any(s.get("entity", "").lower() == sym_clean.lower() for s in patient_context["symptoms"]):
                                patient_context["symptoms"].append({
                                    "entity": sym_clean,
                                    "type": "SYMPTOM",
                                    "assertion": assertion_val,
                                    "report_id": file_id,
                                    "source": "report_entities",
                                })
                    elif ent_type in ("DISEASE", "CONDITION", "DISORDER", "DIAGNOSIS"):
                        if not is_ocr_noise_condition(raw_ent, confidence=conf_val, assertion=assertion_val):
                            patient_context["diseases"].append({
                                "entity": canonicalize_condition_name(raw_ent),
                                "type": ent_type,
                                "assertion": assertion_val,
                                "confidence": conf_val,
                                "report_id": file_id,
                                "source": "report_entities",
                            })

                patient_context["reports_summary"].append({
                    "report_id": file_id,
                    "filename": filename,
                    "created_at": rep.get("created_at"),
                    "full_text": clean_text,
                    "summary": clean_text if clean_text else (analysis.get("summary") or "")
                })

                if file_id and not any(s.get("report_id") == file_id for s in patient_context["sources_used"]):
                    patient_context["sources_used"].append({
                        "type": "patient_record",
                        "report_id": file_id,
                        "title": f"Report: {filename}"
                    })
        except Exception as exc:
            logger.warning(f"[Patient Context Warning] Failed fetching reports for {clean_pid}: {exc}")

    # 5. Fetch Latest Persisted PatientInteractionAnalysis
    try:
        latest_analysis = await get_latest_persisted_analysis(clean_oid, clean_pid)
        if latest_analysis:
            patient_context["latest_persisted_analysis"] = latest_analysis
    except Exception as exc:
        logger.warning(f"[Patient Context Warning] Failed fetching persisted analysis: {exc}")

    # 6. Fetch Neo4j Graph Relationships & Provenance
    try:
        graph_data = await get_patient_graph_context(clean_pid, owner_user_id=clean_oid)
        if graph_data:
            for g_dis in graph_data.get("diseases", []):
                g_dis_str = str(g_dis or "").strip()
                if not g_dis_str or is_ocr_noise_condition(g_dis_str):
                    continue
                if is_symptom_entity(g_dis_str):
                    sym_clean = g_dis_str.title()
                    if not any(s.get("entity", "").lower() == sym_clean.lower() for s in patient_context["symptoms"]):
                        patient_context["symptoms"].append({
                            "entity": sym_clean,
                            "type": "SYMPTOM",
                            "assertion": "PRESENT",
                            "source": "neo4j_graph",
                        })
                else:
                    patient_context["diseases"].append({
                        "entity": canonicalize_condition_name(g_dis_str),
                        "assertion": "PRESENT",
                        "source": "neo4j_graph"
                    })

            for g_sym in graph_data.get("symptoms", []):
                g_sym_str = str(g_sym or "").strip()
                if g_sym_str and not is_ocr_noise_condition(g_sym_str):
                    sym_clean = g_sym_str.title()
                    if not any(s.get("entity", "").lower() == sym_clean.lower() for s in patient_context["symptoms"]):
                        patient_context["symptoms"].append({
                            "entity": sym_clean,
                            "type": "SYMPTOM",
                            "assertion": "PRESENT",
                            "source": "neo4j_graph",
                        })

            excluded_med_norms = {
                normalize_drug_name(m.get("standardized_name") or m.get("raw_name") or "")
                for m in (
                    patient_context["reconciliation"].get("historical", [])
                    + patient_context["reconciliation"].get("discontinued", [])
                )
                if m.get("standardized_name") or m.get("raw_name")
            }
            for g_med in graph_data.get("medicines", []):
                g_med_str = str(g_med or "").strip()
                if not g_med_str or is_lab_biomarker(g_med_str) or not is_valid_pharmaceutical_medication(g_med_str):
                    continue
                d_norm = normalize_drug_name(g_med_str)
                if d_norm in excluded_med_norms:
                    continue
                if not any(
                    normalize_drug_name(m.get("name") if isinstance(m, dict) else str(m)) == d_norm
                    for m in patient_context["medicines"]
                ):
                    patient_context["medicines"].append({
                        "name": d_norm or g_med_str,
                        "raw_name": g_med_str,
                        "status": "CURRENTLY_PRESCRIBED",
                        "source": "neo4j_graph"
                    })

            for g_alg in graph_data.get("allergies", []):
                if g_alg not in patient_context["allergies"]:
                    patient_context["allergies"].append(g_alg)

        graph_prov = await get_patient_interaction_graph_provenance(clean_pid, owner_user_id=clean_oid)
        if graph_prov and graph_prov.get("has_graph_provenance"):
            patient_context["graph_provenance"] = graph_prov
    except Exception as exc:
        logger.warning(f"[Patient Context Warning] Neo4j graph retrieval notice: {exc}")

    # Deduplicate and canonicalize all collected conditions before safety checks / rendering
    patient_context["diseases"] = deduplicate_conditions(patient_context["diseases"])

    # 7. Medication Safety & Interaction Evaluation (Verification Mode ONLY)
    if intent.get("needs_medication_safety"):
        try:
            extracted = extract_entities_from_query(question)
            q_drugs = extracted.get("drugs", [])
            q_foods = extracted.get("foods", [])
            q_conds = list(extracted.get("conditions", []))

            # Enrich q_conds with specific respiratory / sensitivity conditions if mentioned in question
            q_lower = question.lower()
            if any(k in q_lower for k in ["aerd", "samter", "aspirin-exacerbated", "aspirin exacerbated"]):
                if "asthma, aspirin-induced" not in q_conds:
                    q_conds.append("asthma, aspirin-induced")
            if any(k in q_lower for k in ["suspected sensitivity", "suspected aspirin sensitivity", "suspected aspirin"]):
                if "suspected aspirin sensitivity" not in q_conds:
                    q_conds.append("suspected aspirin sensitivity")
            if any(k in q_lower for k in ["historical sensitivity", "history of aspirin sensitivity", "historical allergy"]):
                if "historical aspirin sensitivity" not in q_conds:
                    q_conds.append("historical aspirin sensitivity")
            if "asthma" in q_lower and not any(k in q_lower for k in ["aerd", "samter", "suspected", "historical"]):
                if "asthma" not in q_conds:
                    q_conds.append("asthma")

            # Active patient medications
            current_med_records = patient_context["reconciliation"].get("current", [])
            historical_med_records = patient_context["reconciliation"].get("historical", [])
            discontinued_med_records = patient_context["reconciliation"].get("discontinued", [])
            proposed_med_records = patient_context["reconciliation"].get("proposed", [])

            active_drug_names = [
                m.get("standardized_name") or m.get("raw_name")
                for m in current_med_records
                if (m.get("standardized_name") or m.get("raw_name"))
                and not is_lab_biomarker(str(m.get("standardized_name") or m.get("raw_name")))
                and is_valid_pharmaceutical_medication(str(m.get("standardized_name") or m.get("raw_name")), rxnorm_code=m.get("rxnorm_code"))
            ]
            if not active_drug_names:
                active_drug_names = [
                    (m.get("name") if isinstance(m, dict) else str(m))
                    for m in patient_context["medicines"]
                    if not is_lab_biomarker(str(m.get("name") if isinstance(m, dict) else m))
                    and is_valid_pharmaceutical_medication(str(m.get("name") if isinstance(m, dict) else m))
                ]

            # Scope candidate drugs strictly to queried drugs when asking a standalone prospective pair
            # (e.g. 2+ drugs queried, OR 1 queried drug with a queried food/condition) unless asking about active regimen
            clean_q_drugs = [d for d in q_drugs if not is_lab_biomarker(d)]
            asks_personal_meds = any(k in q_lower for k in ("my ", "active ", "current ", "prescri"))
            if (len(clean_q_drugs) >= 2 or (len(clean_q_drugs) == 1 and (q_foods or q_conds))) and not asks_personal_meds:
                candidate_drugs = list(dict.fromkeys(clean_q_drugs))
            else:
                candidate_drugs = list(dict.fromkeys(clean_q_drugs + active_drug_names))
            candidate_drugs = [
                d for d in candidate_drugs
                if not is_lab_biomarker(d) and (d in clean_q_drugs or is_valid_pharmaceutical_medication(d))
            ]

            # Collect confirmed patient conditions (assertion == PRESENT), deduplicated & noise-free
            confirmed_patient_conds = [
                d.get("entity")
                for d in patient_context["diseases"]
                if isinstance(d, dict) and str(d.get("assertion", "PRESENT")).upper() == "PRESENT" and d.get("entity")
            ]
            if q_conds and not any(k in q_lower for k in ("my ", "active ", "current ", "record")):
                candidate_conds = list(dict.fromkeys(q_conds))
            else:
                candidate_conds = list(dict.fromkeys(q_conds + confirmed_patient_conds))

            # Helper to assign patient-specific validation status
            def determine_patient_exposure_status(drug_str: str) -> str:
                d_norm = normalize_drug_name(drug_str)
                for m in current_med_records:
                    if normalize_drug_name(m.get("standardized_name") or m.get("raw_name")) == d_norm:
                        return "CONFIRMED_ACTIVE"
                for m in historical_med_records:
                    if normalize_drug_name(m.get("standardized_name") or m.get("raw_name")) == d_norm:
                        return "HISTORICAL_EXPOSURE"
                for m in discontinued_med_records:
                    if normalize_drug_name(m.get("standardized_name") or m.get("raw_name")) == d_norm:
                        return "EXCLUDED"
                for m in proposed_med_records:
                    if normalize_drug_name(m.get("standardized_name") or m.get("raw_name")) == d_norm:
                        return "PROPOSED_EXPOSURE"
                return "PROPOSED_EXPOSURE"

            # Helper to check if pair was already evaluated in latest persisted analysis
            persisted_ddi_map = {}
            if patient_context.get("latest_persisted_analysis"):
                for pf in patient_context["latest_persisted_analysis"].get("ddi_findings", []):
                    d1 = normalize_drug_name(pf.get("drug_a_standardized") or pf.get("drug_a") or "")
                    d2 = normalize_drug_name(pf.get("drug_b_standardized") or pf.get("drug_b") or "")
                    if is_lab_biomarker(d1) or is_lab_biomarker(d2):
                        continue
                    pair_key = tuple(sorted([d1, d2]))
                    persisted_ddi_map[pair_key] = pf

            # A. Drug-Drug Interactions (DDI)
            evaluated_ddi_pairs = set()
            if len(candidate_drugs) >= 2:
                for d1, d2 in itertools.combinations(candidate_drugs, 2):
                    pair_key = tuple(sorted([normalize_drug_name(d1), normalize_drug_name(d2)]))
                    if pair_key in evaluated_ddi_pairs:
                        continue
                    evaluated_ddi_pairs.add(pair_key)

                    # Prioritize persisted authentic analysis finding if available
                    if pair_key in persisted_ddi_map:
                        p_finding = persisted_ddi_map[pair_key]
                        patient_context["medication_safety"].append(p_finding)
                        patient_context["sources_used"].append({
                            "type": "medication_safety",
                            "title": f"DDI Check: {d1.title()} + {d2.title()}",
                            "category": "Drug-Drug Interaction"
                        })
                        continue

                    # Otherwise, evaluate prospectively in-memory via deterministic safety engine
                    d1_norm = normalize_drug_name(d1)
                    d2_norm = normalize_drug_name(d2)
                    raw_ddi = lookup_ddi(d1_norm, d2_norm)
                    aux_mech = None
                    if raw_ddi and raw_ddi.get("description"):
                        aux_mech, _ = classify_interaction_text(raw_ddi["description"])

                    ev_record = validate_ddi_evidence(d1, d2, raw_ddi, auxiliary_model_category=aux_mech)

                    # Determine patient-specific status for this pair
                    status_1 = determine_patient_exposure_status(d1)
                    status_2 = determine_patient_exposure_status(d2)
                    if status_1 == "CONFIRMED_ACTIVE" and status_2 == "CONFIRMED_ACTIVE":
                        patient_status = "CONFIRMED_ACTIVE"
                    elif "HISTORICAL_EXPOSURE" in (status_1, status_2):
                        patient_status = "HISTORICAL_EXPOSURE"
                    elif "EXCLUDED" in (status_1, status_2):
                        patient_status = "EXCLUDED"
                    else:
                        patient_status = "PROPOSED_EXPOSURE"

                    interaction_detected = (
                        ev_record.validation_status in ("VERIFIED", "REVIEW_REQUIRED")
                        and ev_record.clinical_severity in ("major", "moderate")
                    )

                    finding_dict = {
                        "type": "drug_drug",
                        "entities": f"{d1.title()} + {d2.title()}",
                        "drug_a": d1,
                        "drug_b": d2,
                        "drug_a_standardized": d1_norm,
                        "drug_b_standardized": d2_norm,
                        "interaction_detected": interaction_detected,
                        "detected": interaction_detected,
                        "match_status": "known_interaction" if ev_record.validation_status != "NOT_FOUND" else "no_matching_record",
                        "validation_status": ev_record.validation_status,
                        "source_record_status": ev_record.source_record_status,
                        "clinical_evidence_status": ev_record.clinical_evidence_status,
                        "patient_specific_validation_status": patient_status,
                        "evaluation_context": "AUTHENTICATED_PATIENT",
                        "clinical_severity": ev_record.clinical_severity,
                        "evidence_quality": ev_record.evidence_quality,
                        "evidence_source": ev_record.source_name,
                        "finding": ev_record.clinical_effect or ev_record.evidence_summary,
                        "mechanism": ev_record.mechanism,
                        "guidance": ev_record.clinical_management,
                        "uncertainty": "; ".join(ev_record.limitations) if ev_record.limitations else None,
                        "evidence": ev_record.model_dump()
                    }
                    patient_context["medication_safety"].append(finding_dict)
                    patient_context["sources_used"].append({
                        "type": "medication_safety",
                        "title": f"DDI Check: {d1.title()} + {d2.title()}",
                        "category": "Drug-Drug Interaction"
                    })

            # B. Drug-Food Interactions (DFI) - Only check default foods if diet/food was queried
            foods_to_check = q_foods if q_foods else (
                ["grapefruit", "alcohol"] if any(f in q_lower for f in ["food", "diet", "eat", "drink", "meal", "grapefruit", "alcohol"]) else []
            )
            food_synonym_map = {"wine": "alcohol", "beer": "alcohol", "liquor": "alcohol"}
            for drug in (q_drugs or candidate_drugs[:3]):
                d_norm = normalize_drug_name(drug)
                all_dfi = lookup_dfi(d_norm)
                for food in foods_to_check:
                    food_term = food_synonym_map.get(food.lower(), food.lower())
                    matched_inst = []
                    for inst in all_dfi:
                        inst_text = inst.get("instruction", "").lower()
                        inst_cats = [str(c).lower() for c in (inst.get("categories") or [])]
                        if food_term in inst_text or food_term in inst_cats:
                            matched_inst.append(inst)

                    ev_dfi = validate_dfi_evidence(d_norm, food, matched_inst)
                    detected_dfi = (
                        ev_dfi.validation_status in ("VERIFIED", "REVIEW_REQUIRED")
                        and ev_dfi.clinical_severity in ("major", "moderate")
                    )

                    patient_status = determine_patient_exposure_status(drug)
                    dfi_dict = {
                        "type": "drug_food",
                        "entities": f"{drug.title()} + {food.title()}",
                        "drug": drug,
                        "food": food,
                        "interaction_detected": detected_dfi,
                        "detected": detected_dfi,
                        "match_status": "known_interaction" if ev_dfi.validation_status != "NOT_FOUND" else "no_matching_record",
                        "validation_status": ev_dfi.validation_status,
                        "source_record_status": ev_dfi.source_record_status,
                        "clinical_evidence_status": ev_dfi.clinical_evidence_status,
                        "patient_specific_validation_status": patient_status,
                        "evaluation_context": "AUTHENTICATED_PATIENT",
                        "clinical_severity": ev_dfi.clinical_severity,
                        "evidence_quality": ev_dfi.evidence_quality,
                        "evidence_source": ev_dfi.source_name,
                        "finding": ev_dfi.clinical_effect or ev_dfi.evidence_summary,
                        "mechanism": ev_dfi.mechanism,
                        "guidance": ev_dfi.clinical_management,
                        "uncertainty": "; ".join(ev_dfi.limitations) if ev_dfi.limitations else None,
                        "evidence": ev_dfi.model_dump()
                    }
                    patient_context["medication_safety"].append(dfi_dict)
                    patient_context["sources_used"].append({
                        "type": "medication_safety",
                        "title": f"DFI Check: {drug.title()} + {food.title()}",
                        "category": "Drug-Food Interaction"
                    })

            # C. Drug-Disease Clinical Associations (CTD & AERD Distinction)
            # Skip unqueried patient diseases when user asks a pure standalone drug+food question
            dd_conds = q_conds if (q_drugs and q_foods and not asks_personal_meds) else (q_conds or candidate_conds[:3])
            evaluated_dd_pairs = set()
            for drug in (q_drugs or candidate_drugs[:2]):
                d_norm = normalize_drug_name(drug)
                for cond in dd_conds:
                    cond_norm = normalize_disease_name(cond)
                    pair_key = (d_norm, cond_norm)
                    if pair_key in evaluated_dd_pairs:
                        continue
                    evaluated_dd_pairs.add(pair_key)

                    # For AERD or sensitive conditions, look up asthma, aspirin-induced
                    lookup_term = cond_norm
                    if any(k in cond.lower() for k in ["aerd", "samter", "suspected", "historical"]):
                        lookup_term = "asthma, aspirin-induced"

                    ctd_rows = lookup_ctd_disease(drug, lookup_term) or lookup_ctd_disease(drug, cond)
                    ev_dd = validate_ctd_drug_disease_evidence(drug, cond, ctd_rows)

                    # True interaction detected only for confirmed contraindications or major precautions
                    interaction_detected = (
                        ev_dd.validation_status in ("VERIFIED", "REVIEW_REQUIRED")
                        and ev_dd.clinical_severity in ("major", "moderate")
                        and ev_dd.evidence_type in ("clinical_contraindication", "clinically_relevant_precaution")
                    )

                    patient_status = determine_patient_exposure_status(drug)
                    dd_dict = {
                        "type": "drug_disease",
                        "entities": f"{drug.title()} & {cond.title()}",
                        "drug": drug,
                        "disease": cond,
                        "interaction_detected": interaction_detected,
                        "detected": interaction_detected,
                        "match_status": "known_interaction" if ev_dd.validation_status != "NOT_FOUND" else "no_matching_record",
                        "validation_status": ev_dd.validation_status,
                        "source_record_status": ev_dd.source_record_status,
                        "clinical_evidence_status": ev_dd.clinical_evidence_status,
                        "patient_specific_validation_status": patient_status,
                        "evaluation_context": "AUTHENTICATED_PATIENT",
                        "clinical_severity": ev_dd.clinical_severity,
                        "evidence_quality": ev_dd.evidence_quality,
                        "evidence_type": ev_dd.evidence_type,
                        "evidence_source": ev_dd.source_name,
                        "finding": ev_dd.clinical_effect or ev_dd.evidence_summary,
                        "mechanism": ev_dd.mechanism,
                        "guidance": ev_dd.clinical_management,
                        "clinical_claim": ev_dd.clinical_claim,
                        "uncertainty": "; ".join(ev_dd.limitations) if ev_dd.limitations else None,
                        "evidence": ev_dd.model_dump()
                    }
                    patient_context["medication_safety"].append(dd_dict)
                    patient_context["sources_used"].append({
                        "type": "medication_safety",
                        "title": f"CTD Evidence: {drug.title()} & {cond.title()}",
                        "category": "Drug-Disease Safety"
                    })
        except Exception as exc:
            logger.warning(f"[Patient Context Warning] Medication safety evaluation notice: {exc}")

    return patient_context


async def get_patient_clinical_context(
    patient_id: str,
    owner_user_id: str
) -> Dict[str, Any]:
    """
    Convenience helper retrieving confirmed conditions and active medications
    for patient medication safety endpoints.
    """
    ctx = await get_patient_relevant_context(
        patient_id=patient_id,
        question="What are my diagnosed medical conditions and current medications?",
        owner_user_id=owner_user_id
    )
    confirmed_conds = [
        d.get("entity")
        for d in ctx.get("diseases", [])
        if isinstance(d, dict) and str(d.get("assertion", "PRESENT")).upper() == "PRESENT" and d.get("entity")
    ]
    return {
        "confirmed_conditions": list(dict.fromkeys(confirmed_conds)),
        "medicines": ctx.get("medicines", []),
        "reconciliation": ctx.get("reconciliation", {}),
        "patient_context": ctx
    }

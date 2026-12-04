"""
Medical Standardization Orchestration Service for Workflow 3.

Coordinates terminology mapping for:
  - DISEASE     -> ICD-11 (WHO API)
  - MEDICINE    -> RxNorm (NLM API)
  - LAB_TEST    -> LOINC (LOINC Search API)

Handles database persistence for MongoDB collection 'standardized_medical_entities'.
"""

import re
import logging
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional

from app.services.icd11_service import search_icd11_disease
from app.services.rxnorm_service import search_rxnorm_medicine
from app.services.loinc_service import search_loinc_lab_test
from app.database.collections import standardized_medical_entities_collection

logger = logging.getLogger(__name__)


def validate_candidate_match(query: str, system: str, code: Optional[str], display: Optional[str]) -> bool:
    """
    Validates whether a candidate concept from a terminology service is a plausible match
    for the query string, rejecting spurious candidates (e.g. 'short' -> LD27.6Z lipodystrophy).
    """
    if not query or not code or not display:
        return False

    q_lower = query.lower().strip()
    d_lower = display.lower().strip()

    # Reject known subword / non-clinical fragments
    if q_lower in ("short", "beat", "known", "history", "acute", "report", "fictional"):
        return False

    # Exact or substring match
    if q_lower in d_lower or d_lower in q_lower:
        return True

    # Common clinical acronym matches
    if "a1c" in q_lower and "a1c" in d_lower:
        return True
    if "hdl" in q_lower and "hdl" in d_lower:
        return True
    if "ldl" in q_lower and "ldl" in d_lower:
        return True

    # Token overlap check
    q_tokens = set(re.findall(r'[a-z0-9]{3,}', q_lower))
    d_tokens = set(re.findall(r'[a-z0-9]{3,}', d_lower))

    if q_tokens and d_tokens and (q_tokens & d_tokens):
        return True

    # Stem / prefix overlap (e.g., hyperlipidemia vs hyperlipoproteinaemia)
    for qt in q_tokens:
        if len(qt) >= 6:
            prefix = qt[:6]
            if any(dt.startswith(prefix) for dt in d_tokens):
                return True

    return False


def standardize_single_entity(
    entity_type: str,
    text: str,
    confidence: float = 1.0,
    assertion: str = "PRESENT",
    normalized_text: Optional[str] = None
) -> Dict[str, Any]:
    """
    Standardizes a single clinical entity based on its entity_type category.
    Performs candidate validation to reject implausible matches.
    """
    cleaned_type = (entity_type or "DISEASE").upper().strip()
    cleaned_text = (text or "").strip()
    norm_query = (normalized_text or cleaned_text).strip()

    if not cleaned_text:
        return {
            "entity_type": cleaned_type,
            "source_text": cleaned_text,
            "normalized_text": norm_query,
            "assertion": assertion,
            "source_confidence": confidence,
            "standardization": {
                "system": "UNKNOWN",
                "code": None,
                "display": None,
                "uri": None,
                "source_text": cleaned_text,
                "match_status": "not_found",
                "candidates": None,
                "error_message": None
            }
        }

    # Route entity category to terminology service
    if cleaned_type in ("DISEASE", "DISEASES", "CONDITION"):
        term_res = search_icd11_disease(norm_query)
        std_type = "DISEASE"
    elif cleaned_type in ("MEDICINE", "MEDICATION", "DRUG", "PRESCRIPTION"):
        term_res = search_rxnorm_medicine(norm_query)
        std_type = "MEDICINE"
    elif cleaned_type in ("LAB_TEST", "LAB_RESULT", "LAB", "TEST", "OBSERVATION"):
        term_res = search_loinc_lab_test(norm_query)
        std_type = "LAB_TEST"
    else:
        logger.info(f"[Standardization] Non-coded entity_type '{cleaned_type}'. Marking not_applicable.")
        term_res = {
            "system": "NOT_APPLICABLE",
            "code": None,
            "display": None,
            "uri": None,
            "source_text": cleaned_text,
            "match_status": "not_applicable",
            "candidates": None,
            "error_message": f"Entity type '{cleaned_type}' is preserved as clinical narrative but not applicable to ICD-11, RxNorm, or LOINC."
        }
        std_type = cleaned_type

    # Candidate validation step: verify match plausibility
    if term_res.get("match_status") in ("matched", "ambiguous"):
        is_valid = validate_candidate_match(
            query=norm_query,
            system=term_res.get("system", ""),
            code=term_res.get("code"),
            display=term_res.get("display")
        )
        if not is_valid:
            logger.warning(
                f"[Standardization Validation] Rejected candidate '{term_res.get('display')}' ({term_res.get('code')}) for query '{cleaned_text}'"
            )
            term_res["match_status"] = "rejected"
            term_res["code"] = None
            term_res["display"] = None
            term_res["error_message"] = f"Candidate validation rejected implausible match for query '{cleaned_text}'"

    return {
        "entity_type": std_type,
        "source_text": cleaned_text,
        "normalized_text": norm_query,
        "assertion": assertion,
        "source_confidence": float(confidence),
        "standardization": term_res
    }


def standardize_batch_entities(
    patient_id: str,
    patient_name: Optional[str],
    report_id: str,
    entities: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Standardizes a batch array of extracted entities.
    """
    results: List[Dict[str, Any]] = []

    for item in entities:
        text = str(item.get("text", "") or item.get("source_text", "") or item.get("entity", ""))
        norm_text = item.get("normalized_entity") or item.get("normalized_text")
        conf_val = item.get("confidence", item.get("source_confidence", 1.0))
        assertion_val = item.get("assertion", "PRESENT")
        try:
            conf = float(conf_val)
        except (ValueError, TypeError):
            conf = 1.0
        etype = str(item.get("entity_type", item.get("type", "DISEASE")))

        std_item = standardize_single_entity(
            entity_type=etype,
            text=text,
            confidence=conf,
            assertion=assertion_val,
            normalized_text=norm_text
        )
        results.append(std_item)

    return {
        "patient_id": patient_id or "UNKNOWN",
        "patient_name": patient_name or "Unknown Patient",
        "report_id": report_id or "UNKNOWN",
        "results": results
    }


async def save_standardized_entities_to_db(
    patient_id: str,
    patient_name: Optional[str],
    report_id: str,
    standardized_results: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """
    Persists standardized entity documents to MongoDB collection 'standardized_medical_entities'.
    Idempotent upsert by (report_id, source_text, entity_type).
    """
    now = datetime.now(timezone.utc)
    docs_to_insert = []

    for item in standardized_results:
        term = item.get("standardization", {})
        match_status = term.get("match_status", "not_found")

        doc = {
            "patient_id": patient_id,
            "patient_name": patient_name or "Unknown Patient",
            "report_id": report_id,
            "entity_type": item.get("entity_type"),
            "source_text": item.get("source_text"),
            "normalized_text": item.get("normalized_text"),
            "assertion": item.get("assertion", "PRESENT"),
            "source_confidence": item.get("source_confidence", 1.0),
            "terminology": {
                "system": term.get("system"),
                "code": term.get("code"),
                "display": term.get("display"),
                "uri": term.get("uri"),
                "candidates": term.get("candidates")
            },
            "match_status": match_status,
            "updated_at": now,
        }
        docs_to_insert.append(doc)

        # Upsert individually per report_id & source_text & entity_type
        await standardized_medical_entities_collection().update_one(
            {
                "report_id": report_id,
                "source_text": item.get("source_text"),
                "entity_type": item.get("entity_type")
            },
            {
                "$set": doc,
                "$setOnInsert": {"created_at": now}
            },
            upsert=True
        )

    logger.info(f"[Standardization DB] Persisted {len(docs_to_insert)} standardized entities to MongoDB.")
    return docs_to_insert

    logger.info(f"[Standardization DB] Persisted {len(docs_to_insert)} standardized entities to MongoDB.")
    return docs_to_insert

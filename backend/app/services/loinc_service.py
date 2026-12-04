"""
LOINC Terminology Service for Workflow 3: Medical Standardization Agent.

Uses the official LOINC Search API with Basic Authentication.
Endpoint: https://loinc.regenstrief.org/searchapi/loincs
"""

import re
import json
import base64
import logging
import urllib.request
import urllib.parse
import urllib.error
from typing import Dict, Any, List, Optional
from app.config import get_settings

logger = logging.getLogger(__name__)


# Common lab tests mapped to LOINC 2.82 standard codes
COMMON_LOINC_TESTS = {
    "hba1c": ("4548-4", "Hemoglobin A1c/Hemoglobin.total in Blood"),
    "hemoglobin a1c": ("4548-4", "Hemoglobin A1c/Hemoglobin.total in Blood"),
    "fasting blood glucose": ("1558-6", "Fasting glucose [Mass/volume] in Serum or Plasma"),
    "fasting glucose": ("1558-6", "Fasting glucose [Mass/volume] in Serum or Plasma"),
    "glucose": ("2345-7", "Glucose [Mass/volume] in Serum or Plasma"),
    "total cholesterol": ("2093-3", "Cholesterol [Mass/volume] in Serum or Plasma"),
    "cholesterol": ("2093-3", "Cholesterol [Mass/volume] in Serum or Plasma"),
    "ldl cholesterol": ("2089-1", "Cholesterol in LDL [Mass/volume] in Serum or Plasma"),
    "hdl cholesterol": ("2085-9", "Cholesterol in HDL [Mass/volume] in Serum or Plasma"),
    "triglycerides": ("2571-8", "Triglyceride [Mass/volume] in Serum or Plasma"),
    "serum creatinine": ("2160-0", "Creatinine [Mass/volume] in Serum or Plasma"),
    "creatinine": ("2160-0", "Creatinine [Mass/volume] in Serum or Plasma"),
    "blood pressure": ("85354-9", "Blood pressure panel with all children optional"),
    "heart rate": ("8867-4", "Heart rate"),
    "temperature": ("8310-5", "Body temperature"),
    "body mass index": ("39156-5", "Body mass index (BMI) [Ratio]"),
    "bmi": ("39156-5", "Body mass index (BMI) [Ratio]"),
}


def search_local_loinc(cleaned_query: str) -> Optional[Dict[str, Any]]:
    """
    Searches known clinical lab tests against LOINC 2.82 standard dictionary.
    """
    q = cleaned_query.lower().strip()
    
    # Exact or substring match in common table
    if q in COMMON_LOINC_TESTS:
        code, name = COMMON_LOINC_TESTS[q]
        return {
            "system": "LOINC",
            "code": code,
            "display": name,
            "uri": f"https://loinc.org/{code}",
            "source_text": cleaned_query,
            "match_status": "matched",
            "candidates": None,
            "error_message": None
        }

    for key, (code, name) in COMMON_LOINC_TESTS.items():
        if key in q or q in key:
            return {
                "system": "LOINC",
                "code": code,
                "display": name,
                "uri": f"https://loinc.org/{code}",
                "source_text": cleaned_query,
                "match_status": "matched",
                "candidates": None,
                "error_message": None
            }

    return None


def _sanitize_loinc_query(query: str) -> str:
    """Sanitizes LOINC query string, removing Lucene special characters."""
    if not query:
        return ""
    return re.sub(r'[\+\-\&\|\!\(\)\{\}\[\]\^\"~*?:\\/]', ' ', query).strip()


def search_loinc_lab_test(query: str) -> Dict[str, Any]:
    """
    Searches official LOINC database for laboratory test or observation query.
    Requires LOINC_USERNAME and LOINC_PASSWORD env variables.
    Returns normalized dict matching TerminologyResult schema.
    """
    cleaned_query = (query or "").strip()
    result_template: Dict[str, Any] = {
        "system": "LOINC",
        "code": None,
        "display": None,
        "uri": None,
        "source_text": cleaned_query,
        "match_status": "not_found",
        "candidates": None,
        "error_message": None
    }

    if not cleaned_query:
        return result_template

    # 1. Check local LOINC dictionary first
    local_match = search_local_loinc(cleaned_query)
    if local_match:
        logger.info(f"[LOINC Local Match] '{cleaned_query}' -> LOINC {local_match['code']} ({local_match['display']})")
        return local_match

    settings = get_settings()
    username = settings.loinc_username
    password = settings.loinc_password
    base_url = settings.loinc_search_url or "https://loinc.regenstrief.org/searchapi/loincs"

    if not username or not password:
        logger.warning(f"[LOINC] Missing credentials for query '{cleaned_query}'.")
        result_template["match_status"] = "not_found"
        result_template["error_message"] = "LOINC_USERNAME or LOINC_PASSWORD not configured."
        return result_template

    search_term = _sanitize_loinc_query(cleaned_query)
    if not search_term:
        return result_template

    search_url = f"{base_url}?query={urllib.parse.quote(search_term)}&rows=5"
    auth_str = f"{username}:{password}"
    b64_auth = base64.b64encode(auth_str.encode("utf-8")).decode("utf-8")

    try:
        req = urllib.request.Request(
            search_url,
            headers={
                "Authorization": f"Basic {b64_auth}",
                "Accept": "application/json"
            }
        )

        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))

            # LOINC API returns 'Results' (capital R) or 'results'
            items: List[Dict[str, Any]] = []
            if isinstance(data, dict):
                items = data.get("Results") or data.get("results") or data.get("loincs") or data.get("items") or []
            elif isinstance(data, list):
                items = data

            if not items:
                logger.info(f"[LOINC No Match] No LOINC records found for '{cleaned_query}'.")
                result_template["match_status"] = "not_found"
                return result_template

            candidates = []
            for it in items:
                code_val = str(it.get("LOINC_NUM") or it.get("loincNumber") or it.get("code") or "")
                name_val = (
                    it.get("LONG_COMMON_NAME")
                    or it.get("longCommonName")
                    or it.get("DisplayName")
                    or it.get("displayName")
                    or it.get("SHORTNAME")
                    or it.get("shortName")
                    or it.get("COMPONENT")
                    or it.get("component")
                    or cleaned_query
                )
                if code_val:
                    candidates.append({
                        "system": "LOINC",
                        "code": code_val,
                        "display": name_val,
                        "component": it.get("COMPONENT") or it.get("component"),
                        "class": it.get("CLASS") or it.get("class"),
                        "status": it.get("STATUS") or it.get("status")
                    })

            if not candidates:
                result_template["match_status"] = "not_found"
                return result_template

            best = candidates[0]
            # Check for exact component / name match or unambiguous top match
            query_lower = cleaned_query.lower()
            exact_match = None
            for c in candidates:
                disp_lower = (c.get("display") or "").lower()
                comp_lower = (c.get("component") or "").lower()
                if query_lower == disp_lower or query_lower == comp_lower:
                    exact_match = c
                    break

            selected = exact_match or best

            # If there are multiple candidates and top doesn't strongly match, mark candidates
            result_template.update({
                "code": selected["code"],
                "display": selected["display"],
                "uri": f"https://loinc.org/{selected['code']}",
                "match_status": "matched",
                "candidates": candidates if len(candidates) > 1 else None
            })
            logger.info(f"[LOINC Match] '{cleaned_query}' -> LOINC {selected['code']} ({selected['display']})")
            return result_template

    except urllib.error.HTTPError as exc:
        if exc.code == 401:
            logger.error(f"[LOINC Auth Error] HTTP 401 Invalid LOINC credentials.")
            result_template["match_status"] = "error"
            result_template["error_message"] = "Authentication failed: Invalid LOINC credentials."
        else:
            logger.error(f"[LOINC Search Error] HTTP {exc.code} for query '{cleaned_query}'.")
            result_template["match_status"] = "error"
            result_template["error_message"] = f"LOINC Search API HTTP error: {exc.code}"
    except Exception as exc:
        logger.error(f"[LOINC Search Exception] Error querying LOINC API: {exc}")
        result_template["match_status"] = "error"
        result_template["error_message"] = f"LOINC Search API error: {str(exc)}"

    return result_template


# Backward-compatibility alias
normalize_lab_test = search_loinc_lab_test

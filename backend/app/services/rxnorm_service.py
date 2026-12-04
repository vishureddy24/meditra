"""
NLM RxNorm Terminology Service for Workflow 3: Medical Standardization Agent.

Uses the official NLM RxNorm REST API (no API key required).
Base URL: https://rxnav.nlm.nih.gov/REST/
"""

import json
import logging
import urllib.request
import urllib.parse
import urllib.error
from typing import Dict, Any, List, Optional
from app.config import get_settings

logger = logging.getLogger(__name__)


def search_rxnorm_medicine(query: str) -> Dict[str, Any]:
    """
    Searches NLM RxNorm for medication name.
    1. Attempts exact name lookup via rxcui.json
    2. Falls back to approximateTerm.json for candidate matching.
    Returns normalized dict matching TerminologyResult schema.
    """
    cleaned_query = (query or "").strip()
    result_template: Dict[str, Any] = {
        "system": "RxNorm",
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

    if cleaned_query.lower() in ("short", "beat", "known", "history", "acute", "report", "fictional") or len(cleaned_query) < 3:
        result_template["match_status"] = "not_found"
        result_template["error_message"] = f"Query '{cleaned_query}' is an unresolvable subword or fragment."
        return result_template

    settings = get_settings()
    base_url = (settings.rxnorm_api_base or "https://rxnav.nlm.nih.gov/REST/").rstrip("/") + "/"

    # Step 1: Exact Name Lookup via rxcui.json
    try:
        exact_url = f"{base_url}rxcui.json?name={urllib.parse.quote(cleaned_query)}"
        req = urllib.request.Request(exact_url, headers={"Accept": "application/json"})

        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            id_group = data.get("idGroup", {})
            rxnorm_ids = id_group.get("rxnormId", [])

            if rxnorm_ids and isinstance(rxnorm_ids, list):
                rxcui = str(rxnorm_ids[0])
                display = cleaned_query

                # Fetch official display name properties
                try:
                    prop_url = f"{base_url}rxcui/{rxcui}/properties.json"
                    prop_req = urllib.request.Request(prop_url, headers={"Accept": "application/json"})
                    with urllib.request.urlopen(prop_req, timeout=5) as p_resp:
                        prop_data = json.loads(p_resp.read().decode("utf-8"))
                        props = prop_data.get("properties", {})
                        if props.get("name"):
                            display = props.get("name")
                except Exception:
                    pass

                result_template.update({
                    "code": rxcui,
                    "display": display,
                    "uri": f"https://mor.nlm.nih.gov/RxNav/search?searchBy=RXCUI&searchTerm={rxcui}",
                    "match_status": "matched"
                })
                logger.info(f"[RxNorm Match Exact] '{cleaned_query}' -> RxCUI {rxcui} ({display})")
                return result_template

    except urllib.error.HTTPError as exc:
        logger.error(f"[RxNorm Exact Search Error] HTTP {exc.code} for query '{cleaned_query}'.")
    except Exception as exc:
        logger.error(f"[RxNorm Exact Search Exception] Error querying RxNorm API for '{cleaned_query}': {exc}")

    # Step 2: Fallback to Approximate Term Search
    try:
        approx_url = f"{base_url}approximateTerm.json?term={urllib.parse.quote(cleaned_query)}&maxEntries=5"
        req = urllib.request.Request(approx_url, headers={"Accept": "application/json"})

        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            candidates_raw = data.get("approximateGroup", {}).get("candidate", [])

            if candidates_raw and isinstance(candidates_raw, list):
                candidates: List[Dict[str, Any]] = []
                for c in candidates_raw:
                    c_rxcui = str(c.get("rxcui", "") or "")
                    c_name = c.get("name")
                    c_score = float(c.get("score") or 0.0)
                    if c_rxcui:
                        candidates.append({
                            "system": "RxNorm",
                            "code": c_rxcui,
                            "display": c_name,
                            "uri": f"https://mor.nlm.nih.gov/RxNav/search?searchBy=RXCUI&searchTerm={c_rxcui}",
                            "score": c_score
                        })

                if not candidates:
                    result_template["match_status"] = "not_found"
                    return result_template

                best = candidates[0]
                top_score = best["score"]

                # Ambiguity detection: multiple candidates with low score (< 20) or tied scores with vague terms
                if len(candidates) > 1 and (top_score < 20.0 or (len(candidates) > 2 and candidates[0]["score"] == candidates[1]["score"] and not best["display"])):
                    result_template.update({
                        "code": best["code"],
                        "display": best["display"] or cleaned_query,
                        "uri": best["uri"],
                        "match_status": "ambiguous",
                        "candidates": candidates
                    })
                    logger.info(f"[RxNorm Ambiguous] '{cleaned_query}' has multiple ambiguous candidates.")
                    return result_template

                result_template.update({
                    "code": best["code"],
                    "display": best["display"] or cleaned_query,
                    "uri": best["uri"],
                    "match_status": "matched",
                    "candidates": candidates if len(candidates) > 1 else None
                })
                logger.info(f"[RxNorm Match Approx] '{cleaned_query}' -> RxCUI {best['code']} ({best['display']})")
                return result_template

            result_template["match_status"] = "not_found"
            return result_template

    except urllib.error.HTTPError as exc:
        logger.error(f"[RxNorm Approx Search Error] HTTP {exc.code} for query '{cleaned_query}'.")
        result_template["match_status"] = "error"
        result_template["error_message"] = f"RxNorm HTTP error: {exc.code}"
    except Exception as exc:
        logger.error(f"[RxNorm Approx Search Exception] Error querying RxNorm API for '{cleaned_query}': {exc}")
        result_template["match_status"] = "error"
        result_template["error_message"] = f"RxNorm error: {str(exc)}"

    return result_template


# Backward-compatibility alias
normalize_medicine = search_rxnorm_medicine

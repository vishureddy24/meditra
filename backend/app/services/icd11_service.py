"""
WHO ICD-11 Terminology Service for Workflow 3: Medical Standardization Agent.

Uses the official WHO ICD-11 MMS REST API with OAuth 2.0 Client Credentials.
Linearization: 2026-01 MMS search.
"""

import re
import time
import json
import logging
import urllib.request
import urllib.parse
import urllib.error
from typing import Dict, Any, Optional, List
from app.config import get_settings

logger = logging.getLogger(__name__)

# Token caching variables
_cached_token: Optional[str] = None
_token_expires_at: float = 0.0


def _clean_html_tags(text: str) -> str:
    """Strips <em> and other HTML tags from WHO title strings."""
    if not text:
        return ""
    return re.sub(r"<[^>]+>", "", text).strip()


def get_who_access_token(force_refresh: bool = False) -> Optional[str]:
    """
    Acquires or retrieves a cached OAuth 2.0 access token from WHO API.
    Uses Client Credentials grant type with scope 'icdapi_access'.
    """
    global _cached_token, _token_expires_at

    now = time.time()
    if not force_refresh and _cached_token and now < (_token_expires_at - 60):
        return _cached_token

    settings = get_settings()
    client_id = settings.who_icd_client_id
    client_secret = settings.who_icd_client_secret
    token_url = settings.who_icd_token_url or "https://icdaccessmanagement.who.int/connect/token"

    if not client_id or not client_secret:
        logger.warning("[ICD-11] WHO_ICD_CLIENT_ID or WHO_ICD_CLIENT_SECRET not configured.")
        return None

    try:
        data = urllib.parse.urlencode({
            "client_id": client_id,
            "client_secret": client_secret,
            "grant_type": "client_credentials",
            "scope": "icdapi_access"
        }).encode("utf-8")

        req = urllib.request.Request(
            token_url,
            data=data,
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        )

        with urllib.request.urlopen(req, timeout=10) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            access_token = body.get("access_token")
            expires_in = int(body.get("expires_in", 3600))

            if access_token:
                _cached_token = access_token
                _token_expires_at = now + expires_in
                logger.info("[ICD-11] Successfully acquired WHO OAuth access token.")
                return access_token

    except urllib.error.HTTPError as exc:
        logger.error(f"[ICD-11 Auth Error] HTTP {exc.code} during WHO token acquisition.")
    except Exception as exc:
        logger.error(f"[ICD-11 Auth Exception] Failed to obtain token: {exc}")

    return None


def search_icd11_disease(query: str) -> Dict[str, Any]:
    """
    Searches official WHO ICD-11 2026-01 MMS linearization for a disease term.
    Returns normalized standardization dict matching TerminologyResult schema.
    """
    cleaned_query = (query or "").strip()
    result_template: Dict[str, Any] = {
        "system": "ICD-11",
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

    # Reject non-clinical / subword fragments
    if cleaned_query.lower() in ("short", "beat", "known", "history", "acute", "report", "fictional") or len(cleaned_query) < 3:
        result_template["match_status"] = "not_found"
        result_template["error_message"] = f"Query '{cleaned_query}' is an unresolvable subword or fragment."
        return result_template

    settings = get_settings()
    if not settings.who_icd_client_id or not settings.who_icd_client_secret:
        result_template["match_status"] = "error"
        result_template["error_message"] = "WHO_ICD_CLIENT_ID or WHO_ICD_CLIENT_SECRET not configured."
        return result_template

    token = get_who_access_token()
    if not token:
        result_template["match_status"] = "error"
        result_template["error_message"] = "Failed to obtain WHO ICD-11 OAuth access token."
        return result_template

    base_search_url = settings.who_icd_search_url or "https://id.who.int/icd/release/11/2026-01/mms/search"
    search_url = f"{base_search_url}?q={urllib.parse.quote(cleaned_query)}"

    def _execute_search(tok: str):
        r = urllib.request.Request(
            search_url,
            headers={
                "Authorization": f"Bearer {tok}",
                "API-Version": "v2",
                "Accept": "application/json",
                "Accept-Language": "en"
            }
        )
        with urllib.request.urlopen(r, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))

    try:
        try:
            data = _execute_search(token)
        except urllib.error.HTTPError as http_err:
            if http_err.code == 401:
                # Token may have expired, force refresh once
                logger.info("[ICD-11] 401 received, attempting token refresh...")
                token = get_who_access_token(force_refresh=True)
                if not token:
                    result_template["match_status"] = "error"
                    result_template["error_message"] = "WHO ICD-11 token refresh failed (401 Unauthorized)."
                    return result_template
                data = _execute_search(token)
            else:
                raise http_err

        entities = data.get("destinationEntities", [])
        if not entities or not isinstance(entities, list):
            result_template["match_status"] = "not_found"
            return result_template

        candidates: List[Dict[str, Any]] = []
        for ent in entities[:5]:
            c_code = ent.get("theCode")
            c_uri = ent.get("id") or ent.get("stemId")
            c_title = _clean_html_tags(ent.get("title", ""))
            c_score = ent.get("score")
            candidates.append({
                "system": "ICD-11",
                "code": c_code,
                "display": c_title,
                "uri": c_uri,
                "score": c_score
            })

        best = entities[0]
        code = best.get("theCode")
        uri = best.get("id") or best.get("stemId")
        clean_title = _clean_html_tags(best.get("title", ""))
        score = float(best.get("score") or 0.0)

        if not code and not uri:
            result_template["match_status"] = "not_found"
            return result_template

        # If score is very low and multiple items exist, flag ambiguous
        if len(entities) > 1 and score < 0.2:
            result_template.update({
                "code": code,
                "display": clean_title or cleaned_query,
                "uri": uri,
                "match_status": "ambiguous",
                "candidates": candidates
            })
            return result_template

        result_template.update({
            "code": code,
            "display": clean_title or cleaned_query,
            "uri": uri,
            "match_status": "matched",
            "candidates": candidates if len(candidates) > 1 else None
        })
        logger.info(f"[ICD-11 Match] '{cleaned_query}' -> {code} ({clean_title})")
        return result_template

    except urllib.error.HTTPError as exc:
        logger.error(f"[ICD-11 Search Error] HTTP {exc.code} for query '{cleaned_query}'.")
        result_template["match_status"] = "error"
        result_template["error_message"] = f"WHO ICD-11 HTTP error: {exc.code}"
    except Exception as exc:
        logger.error(f"[ICD-11 Search Exception] Error querying WHO API for '{cleaned_query}': {exc}")
        result_template["match_status"] = "error"
        result_template["error_message"] = f"WHO ICD-11 error: {str(exc)}"

    return result_template


# Backward-compatibility alias
normalize_disease = search_icd11_disease

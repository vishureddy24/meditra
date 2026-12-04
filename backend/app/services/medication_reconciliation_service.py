"""
Medication Reconciliation and Temporal Exposure Service for MediTra AI.

Implements authoritative patient medication history across longitudinal clinical reports:
1. Reconciles raw extracted medications into structured, standardized exposures.
2. Supports all six clinical statuses:
     - CURRENTLY_PRESCRIBED (Clinician-prescribed active prescription)
     - PATIENT_REPORTED (Patient-stated active medication intake)
     - HISTORICAL (Documented prior therapy or past medical history)
     - DISCONTINUED (Explicitly stopped, ceased, or withdrawn)
     - PROPOSED (Planned or recommended, not yet initiated)
     - UNCERTAIN (Documented without unambiguous temporal or dosage context)
3. Preserves per-report provenance and never overwrites historical exposures.
4. Distinguishes clinician-prescribed vs patient-reported status.
5. Does not infer current status from report recency alone.
6. Explicitly discloses limitations when dosage, frequency, or status is unverified.
"""

import re
import uuid
import hashlib
import logging
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, Tuple

from app.database import (
    reports_collection,
    medical_entities_collection,
    standardized_medical_entities_collection,
    patient_profiles_collection,
    medication_reconciliation_history_collection
)
from app.services.medication_safety.normalization import (
    PHARMACEUTICAL_ALLOWLIST,
    normalize_drug_name,
    get_entity_match_info,
    is_lab_biomarker,
    is_valid_pharmaceutical_medication,
    is_test_report_record,
)

logger = logging.getLogger(__name__)

# Valid reconciliation statuses
VALID_STATUSES = {
    "CURRENTLY_PRESCRIBED",
    "PATIENT_REPORTED",
    "HISTORICAL",
    "DISCONTINUED",
    "PROPOSED",
    "UNCERTAIN"
}

# Regex patterns for clinical status detection
DISCONTINUED_PATTERNS = [
    r"\b(?:discontinued|d/c(?:'d)?|stopped|ceased|withdrawn|no longer taking|off of|held)\b",
    r"\b(?:switch(?:ed)? from|swapped out)\b",
]

HISTORICAL_PATTERNS = [
    r"\b(?:history of|prior (?:to|therapy|medication|use)|previously took|past medical history|past meds)\b",
    r"\b(?:completed (?:course|regimen|therapy)|past treatment)\b",
]

PROPOSED_PATTERNS = [
    r"\b(?:plan to start|consider(?:ing)?|proposed|recommended to initiate|will start|to be started)\b",
    r"\b(?:pending (?:labs|clearance)|suggested)\b",
]

PRESCRIBED_PATTERNS = [
    r"\b(?:rx:|prescribed|prescription:|discharge (?:meds|medications):|current (?:meds|medications):|active orders:)\b",
    r"\b(?:take|sig:|dispense|refill|tablet|capsule|mg daily|bid|tid|qid|prn)\b",
    r"\b(?:treatment plan|antiplatelet therapy|lipid[- ]lowering therapy|beta[- ]blocker|ace inhibitor|antihypertensive therapy|under medical supervision)\b",
]

# Patterns for dosage and route extraction
STRENGTH_PATTERN = re.compile(
    r"\b(\d+(?:\.\d+)?\s*(?:mg|mcg|microgram|g|gram|ml|milliliter|units?|iu|meq)(?:/\w+)?)\b",
    re.IGNORECASE
)
FREQUENCY_PATTERN = re.compile(
    r"\b(once daily|twice daily|thrice daily|bid|tid|qid|q\d+h|prn|as needed|at bedtime|daily|every morning|every night)\b",
    re.IGNORECASE
)
ROUTE_PATTERN = re.compile(
    r"\b(oral(?:ly)?|by mouth|po|subcutaneous(?:ly)?|sq|sc|intravenous(?:ly)?|iv|intramuscular(?:ly)?|im|topical(?:ly)?|inhalation|sublingual)\b",
    re.IGNORECASE
)
FORM_PATTERN = re.compile(
    r"\b(tablets?|capsules?|solution|suspension|inhaler|injection|patch|drops?|syrup|cream|ointment)\b",
    re.IGNORECASE
)


def _slugify(text: str) -> str:
    """Creates safe deterministic identifier slug."""
    clean = re.sub(r'[^a-zA-Z0-9]+', '_', text.strip().lower()).strip('_')
    return clean[:30] if clean else "med"


_ALLOWLIST_TERMS_SORTED = sorted(
    [t for t in PHARMACEUTICAL_ALLOWLIST if len(t) >= 4],
    key=len,
    reverse=True,
)
_ALLOWLIST_TEXT_REGEX = re.compile(
    r"\b(" + "|".join(re.escape(t) for t in _ALLOWLIST_TERMS_SORTED) + r")\b",
    re.IGNORECASE,
)


def extract_medication_mentions_from_text(clean_text: str) -> List[Dict[str, str]]:
    """
    Extracts validated pharmaceutical medication mentions and their surrounding context
    from clinical report text, handling both inline dosages and treatment-plan listings
    while excluding lab biomarker lines, allergies, and negated mentions.
    """
    if not clean_text or not str(clean_text).strip():
        return []

    results: List[Dict[str, str]] = []
    seen_concepts = set()
    in_allergy_section = False
    current_section_hint = ""

    for line in str(clean_text).splitlines():
        line_str = line.strip()
        if not line_str:
            continue
        low = line_str.lower()

        # Detect section headers cleanly
        if re.search(r"\ballerg(?:y|ies)\b", low) and len(line_str) < 60:
            in_allergy_section = True
            continue
        if any(
            h in low
            for h in (
                "treatment plan",
                "current medications",
                "discharge medications",
                "medications",
                "prescriptions",
                "discharge summary",
                "assessment",
                "plan",
            )
        ) and len(line_str) < 80:
            in_allergy_section = False
            current_section_hint = f"Section: {line_str}"

        if in_allergy_section or is_lab_biomarker(line_str):
            continue
        if any(neg in low for neg in ("allergic to", "allergy to", "no known drug allergies", "nkda")):
            continue

        line_candidates: List[Tuple[str, str]] = []

        # 1) Drug + Dose matches (never match lab units like mg/dL, ng/mL)
        dose_matches = re.finditer(
            r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+(\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml))(?!\s*/\s*(?:dl|l|ml|ul|mm3|hpf)\b)\b',
            line_str,
        )
        for cm in dose_matches:
            raw_med = cm.group(1).strip()
            dose_tok = cm.group(2).strip()
            if is_valid_pharmaceutical_medication(raw_med):
                line_candidates.append((f"{raw_med} {dose_tok}", raw_med))

        # 2) Allowlisted pharmaceutical drugs in treatment plans / bullets / clinical lines
        for m in _ALLOWLIST_TEXT_REGEX.finditer(line_str):
            matched_term = m.group(1).strip()
            prefix_ctx = low[max(0, m.start() - 18):m.start()]
            if re.search(r"\b(?:no|not|without|avoid|denies|allerg\w*\s+to)\s+$", prefix_ctx):
                continue
            if is_valid_pharmaceutical_medication(matched_term):
                line_candidates.append((matched_term, matched_term))

        for raw_mention, base_name in line_candidates:
            std_key = normalize_drug_name(base_name) or base_name.lower()
            if std_key in seen_concepts:
                continue
            seen_concepts.add(std_key)
            ctx = f"{current_section_hint} {line_str}".strip() if current_section_hint else line_str
            results.append({
                "raw_name": raw_mention,
                "context": ctx,
            })

    return results


def parse_medication_mention(
    raw_name: str,
    context_sentence: str = "",
    source_type: str = "clinical_report",
    is_patient_intake: bool = False
) -> Dict[str, Any]:
    """
    Parses a single medication mention into a structured exposure record.
    Extracts strength, frequency, route, dosage form, and determines the initial clinical status.
    """
    full_text = f"{raw_name} {context_sentence}".strip()

    # Clean frequency, route, and dosage form from raw_name before drug lookup
    cleaned_drug_query = raw_name
    for pat in [FREQUENCY_PATTERN, ROUTE_PATTERN, FORM_PATTERN, STRENGTH_PATTERN]:
        cleaned_drug_query = pat.sub("", cleaned_drug_query)
    cleaned_drug_query = re.sub(r"\s+", " ", cleaned_drug_query).strip() or raw_name

    match_info = get_entity_match_info(cleaned_drug_query)
    std_name = match_info.normalized_name

    # Extract Dosage Details
    strength_match = STRENGTH_PATTERN.search(full_text)
    strength = strength_match.group(1) if strength_match else None

    frequency_match = FREQUENCY_PATTERN.search(full_text)
    frequency = frequency_match.group(1).upper() if frequency_match else None

    route_match = ROUTE_PATTERN.search(full_text)
    route = route_match.group(1).lower() if route_match else None

    form_match = FORM_PATTERN.search(full_text)
    dosage_form = form_match.group(1).lower() if form_match else None

    # Dose and frequency formulation
    dose_and_frequency = None
    if strength and frequency:
        dose_and_frequency = f"{strength} {frequency}"
    elif strength:
        dose_and_frequency = strength
    elif frequency:
        dose_and_frequency = frequency

    # Status Determination
    status = "UNCERTAIN"
    c_lower = context_sentence.lower()

    if is_patient_intake or source_type == "patient_profile":
        status = "PATIENT_REPORTED"
    elif any(re.search(pat, c_lower) for pat in DISCONTINUED_PATTERNS):
        status = "DISCONTINUED"
    elif any(re.search(pat, c_lower) for pat in HISTORICAL_PATTERNS):
        status = "HISTORICAL"
    elif any(re.search(pat, c_lower) for pat in PROPOSED_PATTERNS):
        status = "PROPOSED"
    elif any(re.search(pat, c_lower) for pat in PRESCRIBED_PATTERNS) or source_type == "prescription_order":
        status = "CURRENTLY_PRESCRIBED"
    elif strength or frequency:
        # Documented dosage with no past/stop indicators is a prescription mention
        status = "CURRENTLY_PRESCRIBED"
    else:
        status = "UNCERTAIN"

    # Limitations & Disclosures
    limitations = []
    if not strength:
        limitations.append("Dosage strength not documented in source text.")
    if not frequency:
        limitations.append("Frequency of administration not documented in source text.")
    if not route:
        limitations.append("Route of administration not specified.")
    if status == "UNCERTAIN":
        limitations.append("Temporal status (active vs historical) unconfirmed from clinical text alone.")

    verification_status = "VERIFIED" if match_info.resolution_status in ("resolved", "combination") and status != "UNCERTAIN" else "REVIEW_REQUIRED"

    return {
        "raw_name": raw_name.strip(),
        "standardized_name": std_name,
        "rxnorm_code": match_info.code,
        "active_ingredients": match_info.constituents if match_info.is_combination else [std_name],
        "is_combination": match_info.is_combination,
        "brand_name": raw_name.strip() if raw_name.strip().lower() != std_name.lower() else None,
        "strength": strength,
        "dosage_form": dosage_form,
        "dose_and_frequency": dose_and_frequency,
        "frequency": frequency,
        "route": route,
        "status": status,
        "is_patient_reported": (status == "PATIENT_REPORTED"),
        "is_clinician_prescribed": (status in ("CURRENTLY_PRESCRIBED", "PROPOSED", "DISCONTINUED")),
        "verification_status": verification_status,
        "limitations": limitations,
        "confidence": 0.95 if match_info.resolution_status == "resolved" else 0.70
    }


def reconcile_longitudinal_exposures(
    exposures: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Reconciles an array of longitudinal medication exposures across multiple reports.
    Preserves all original exposure instances.
    Produces an authoritative current status for each distinct medication concept:
      - CURRENTLY_PRESCRIBED
      - PATIENT_REPORTED
      - HISTORICAL
      - DISCONTINUED
      - PROPOSED
      - UNCERTAIN
    """
    # Group exposures by standardized concept (e.g. 'metformin')
    by_concept: Dict[str, List[Dict[str, Any]]] = {}
    for exp in exposures:
        c_name = exp.get("standardized_name") or exp.get("raw_name", "").lower()
        by_concept.setdefault(c_name, []).append(exp)

    current_meds: List[Dict[str, Any]] = []
    historical_meds: List[Dict[str, Any]] = []
    discontinued_meds: List[Dict[str, Any]] = []
    proposed_meds: List[Dict[str, Any]] = []
    uncertain_meds: List[Dict[str, Any]] = []

    for concept_name, concept_exps in by_concept.items():
        # Sort by observation date ascending
        sorted_exps = sorted(
            concept_exps,
            key=lambda x: str(x.get("observation_date") or x.get("created_at") or "")
        )

        # Look for explicit discontinuation in any encounter
        discontinued_instances = [e for e in sorted_exps if e["status"] == "DISCONTINUED"]
        prescribed_instances = [e for e in sorted_exps if e["status"] == "CURRENTLY_PRESCRIBED"]
        reported_instances = [e for e in sorted_exps if e["status"] == "PATIENT_REPORTED"]
        historical_instances = [e for e in sorted_exps if e["status"] == "HISTORICAL"]
        proposed_instances = [e for e in sorted_exps if e["status"] == "PROPOSED"]
        uncertain_instances = [e for e in sorted_exps if e["status"] == "UNCERTAIN"]

        latest_exp = sorted_exps[-1]

        # Resolution Rules (Never infer status from recency alone):
        if discontinued_instances:
            # Check if there is a subsequent explicit new prescription AFTER the discontinuation
            disc_idx = sorted_exps.index(discontinued_instances[-1])
            restarted = any(e["status"] in ("CURRENTLY_PRESCRIBED", "PATIENT_REPORTED") for e in sorted_exps[disc_idx+1:])
            if not restarted:
                reconciled_item = dict(discontinued_instances[-1])
                reconciled_item["reconciliation_notes"] = f"Explicitly discontinued in report {discontinued_instances[-1].get('report_id')}. Prior prescriptions archived."
                discontinued_meds.append(reconciled_item)
                continue

        if prescribed_instances:
            # Active clinician prescription exists
            latest_prescribed = prescribed_instances[-1]
            reconciled_item = dict(latest_prescribed)
            reconciled_item["historical_instances_count"] = len(sorted_exps)
            current_meds.append(reconciled_item)
        elif reported_instances:
            # Patient reported intake
            latest_reported = reported_instances[-1]
            reconciled_item = dict(latest_reported)
            reconciled_item["historical_instances_count"] = len(sorted_exps)
            current_meds.append(reconciled_item)
        elif proposed_instances and not historical_instances:
            proposed_meds.append(dict(proposed_instances[-1]))
        elif historical_instances:
            historical_meds.append(dict(historical_instances[-1]))
        else:
            uncertain_meds.append(dict(uncertain_instances[-1]))

    return {
        "current_medications": current_meds,
        "historical_medications": historical_meds,
        "discontinued_medications": discontinued_meds,
        "proposed_medications": proposed_meds,
        "uncertain_medications": uncertain_meds,
        "total_exposures_evaluated": len(exposures),
        "total_unique_concepts": len(by_concept)
    }


async def reconcile_patient_medications(
    owner_user_id: str,
    patient_id: str,
    synthetic_exposures: Optional[List[Dict[str, Any]]] = None,
    reconciliation_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Authoritative medication reconciliation pipeline for an authenticated patient:
    1. Enforces strict owner_user_id scoping.
    2. Gathers exposures from:
       - MongoDB `standardized_medical_entities`
       - MongoDB `medical_entities`
       - MongoDB `reports` clean text
       - MongoDB `patient_profiles`
       - Optional synthetic exposures for verification fixtures
    3. Reconciles into structured temporal categories.
    4. Persists authoritative snapshot to MongoDB `medication_reconciliation_history`.
    5. Syncs :MedicationExposure nodes into Neo4j knowledge graph.
    """
    if not owner_user_id or not patient_id:
        raise ValueError("Both owner_user_id and patient_id are required for medication reconciliation.")

    clean_pid = str(patient_id or "").strip().lower()
    clean_oid = str(owner_user_id or "").strip().lower()
    is_synthetic_run = bool(
        synthetic_exposures is not None or
        any(clean_pid.startswith(p) for p in ("synth", "fixture", "test_synth", "mock", "temp_synth")) or
        any(clean_oid.startswith(p) for p in ("synth", "fixture", "test_synth", "mock", "temp_synth")) or
        clean_oid in ("", "n8n_pipeline_agent", "system", "anonymous", "mock_owner", "test_owner")
    )

    all_exposures: List[Dict[str, Any]] = []

    # 1. Gather from synthetic fixtures if provided (for isolated testing)
    if synthetic_exposures:
        for idx, synth in enumerate(synthetic_exposures):
            raw_synth_name = synth.get("raw_name") or synth.get("name", "")
            if not raw_synth_name or is_lab_biomarker(raw_synth_name):
                continue
            synth_exp = parse_medication_mention(
                raw_name=raw_synth_name,
                context_sentence=synth.get("context", ""),
                source_type=synth.get("source_type", "synthetic_fixture"),
                is_patient_intake=synth.get("is_patient_reported", False)
            )
            # Override with explicit values if provided in fixture
            for k in ("status", "strength", "frequency", "route", "start_date", "end_date", "report_id", "observation_date"):
                if synth.get(k):
                    synth_exp[k] = synth[k]

            rep_id = synth_exp.get("report_id") or "synth_rpt"
            slug = _slugify(synth_exp["standardized_name"])
            synth_exp["exposure_id"] = f"exp_{owner_user_id[:8]}_{patient_id[:8]}_{rep_id}_{slug}_{idx+1}"
            synth_exp["owner_user_id"] = owner_user_id
            synth_exp["patient_id"] = patient_id
            synth_exp["observation_date"] = synth.get("observation_date") or datetime.now(timezone.utc).isoformat()
            all_exposures.append(synth_exp)

    # 2. Gather from MongoDB `patient_profiles` (Patient-reported medications)
    try:
        profile = await patient_profiles_collection().find_one({"uid": patient_id})
        if profile and "medications" in profile:
            for p_med in profile.get("medications", []):
                m_name = p_med if isinstance(p_med, str) else p_med.get("name", "")
                if m_name and is_valid_pharmaceutical_medication(m_name):
                    exp = parse_medication_mention(
                        raw_name=m_name,
                        context_sentence="Patient self-reported active medication intake on health profile.",
                        source_type="patient_profile",
                        is_patient_intake=True
                    )
                    exp["exposure_id"] = f"exp_{owner_user_id[:8]}_{patient_id[:8]}_profile_{_slugify(m_name)}"
                    exp["owner_user_id"] = owner_user_id
                    exp["patient_id"] = patient_id
                    exp["report_id"] = "patient_profile"
                    exp["observation_date"] = profile.get("updated_at") or profile.get("created_at") or datetime.now(timezone.utc).isoformat()
                    all_exposures.append(exp)
    except Exception as exc:
        logger.warning(f"[Medication Reconciliation] Profile retrieval error: {exc}")

    # 3. Gather from MongoDB `reports` and `medical_entities` (Clinician reports)
    try:
        # Enforce owner scoping on report query
        cursor = reports_collection().find({
            "uid": patient_id,
            "status": {"$in": ["processed", "completed"]}
        })
        async for rep in cursor:
            # Check owner isolation if owner_user_id field exists on report
            rep_owner = rep.get("owner_user_id") or rep.get("uid")
            if rep_owner != owner_user_id and rep_owner != patient_id:
                logger.warning(f"[Security Guard] Skipped cross-tenant report {rep.get('file_id')}")
                continue

            if not is_synthetic_run and is_test_report_record(rep):
                continue

            file_id = rep.get("file_id") or str(rep.get("_id"))
            clean_text = rep.get("clean_text") or rep.get("raw_text") or ""
            obs_date = rep.get("created_at") or datetime.now(timezone.utc).isoformat()
            if isinstance(obs_date, datetime):
                obs_date = obs_date.isoformat()

            # Scan text for validated prescription & treatment-plan mentions
            seen_report_concepts = set()
            for med_hit in extract_medication_mentions_from_text(clean_text):
                parsed_exp = parse_medication_mention(
                    raw_name=med_hit["raw_name"],
                    context_sentence=med_hit["context"],
                    source_type="clinical_report",
                    is_patient_intake=False
                )
                slug = _slugify(parsed_exp["standardized_name"])
                if slug in seen_report_concepts:
                    continue
                seen_report_concepts.add(slug)
                owner_patient_hash = hashlib.sha256(f"{owner_user_id}:{patient_id}".encode()).hexdigest()[:8]
                parsed_exp["exposure_id"] = f"exp_{owner_patient_hash}_{file_id[:8]}_{slug}"
                parsed_exp["owner_user_id"] = owner_user_id
                parsed_exp["patient_id"] = patient_id
                parsed_exp["report_id"] = file_id
                parsed_exp["observation_date"] = obs_date
                all_exposures.append(parsed_exp)
    except Exception as exc:
        logger.warning(f"[Medication Reconciliation] Reports retrieval error: {exc}")

    # 3b. Gather MEDICINE entities from standardized_medical_entities & medical_entities (non-test only)
    try:
        existing_pairs = {
            (str(e.get("report_id") or ""), _slugify(str(e.get("standardized_name") or "")))
            for e in all_exposures
        }

        async def _ingest_entity_med(raw_m: str, report_id: str, ctx_sentence: str = "", rxnorm: Optional[str] = None, obs_dt: Optional[str] = None):
            if not raw_m or is_lab_biomarker(raw_m) or not is_valid_pharmaceutical_medication(raw_m, rxnorm_code=rxnorm):
                return
            parsed_exp = parse_medication_mention(
                raw_name=raw_m,
                context_sentence=ctx_sentence or f"Documented prescription {raw_m}",
                source_type="clinical_report",
                is_patient_intake=False,
            )
            slug = _slugify(parsed_exp["standardized_name"])
            if (report_id, slug) in existing_pairs:
                return
            existing_pairs.add((report_id, slug))
            owner_patient_hash = hashlib.sha256(f"{owner_user_id}:{patient_id}".encode()).hexdigest()[:8]
            parsed_exp["exposure_id"] = f"exp_{owner_patient_hash}_{str(report_id)[:8]}_{slug}"
            parsed_exp["owner_user_id"] = owner_user_id
            parsed_exp["patient_id"] = patient_id
            parsed_exp["report_id"] = report_id
            parsed_exp["observation_date"] = obs_dt or datetime.now(timezone.utc).isoformat()
            all_exposures.append(parsed_exp)

        std_cursor = standardized_medical_entities_collection().find({"patient_id": patient_id})
        async for std_doc in std_cursor:
            if not is_synthetic_run and is_test_report_record(std_doc):
                continue
            ent_type = str(std_doc.get("entity_type") or "").upper().strip()
            if ent_type not in ("MEDICINE", "MEDICATION", "DRUG", "PRESCRIPTION"):
                continue
            rep_id = str(std_doc.get("report_id") or "unknown")
            raw_m = str(std_doc.get("standardized_name") or std_doc.get("source_text") or "").strip()
            await _ingest_entity_med(raw_m, rep_id, ctx_sentence=str(std_doc.get("source_text") or ""))

        med_cursor = medical_entities_collection().find({"patient_id": patient_id})
        async for me_doc in med_cursor:
            if not is_synthetic_run and is_test_report_record(me_doc):
                continue
            rep_id = str(me_doc.get("report_id") or "unknown")
            for ent in (me_doc.get("standardized_entities") or []) + (me_doc.get("entities") or []):
                if not isinstance(ent, dict):
                    continue
                ent_type = str(ent.get("entity_type") or ent.get("type") or "").upper().strip()
                if ent_type not in ("MEDICINE", "MEDICATION", "DRUG", "PRESCRIPTION"):
                    continue
                raw_m = str(ent.get("source_text") or ent.get("entity") or ent.get("name") or "").strip()
                await _ingest_entity_med(raw_m, rep_id, ctx_sentence=raw_m)
    except Exception as exc:
        logger.warning(f"[Medication Reconciliation] Entities retrieval error: {exc}")

    # 4. Reconcile exposures across reports
    reconciliation_result = reconcile_longitudinal_exposures(all_exposures)
    now = datetime.now(timezone.utc)

    if reconciliation_id:
        effective_rec_id = reconciliation_id
    elif is_synthetic_run:
        # Deterministic snapshot ID for synthetic test suites to maintain test repeatability
        synth_fingerprint = hashlib.sha256(
            str(sorted([(e.get("name"), e.get("context")) for e in (synthetic_exposures or all_exposures)])).encode()
        ).hexdigest()[:8]
        effective_rec_id = f"rec_synth_{owner_user_id[:8]}_{patient_id[:8]}_{synth_fingerprint}"
    else:
        effective_rec_id = f"rec_{owner_user_id[:8]}_{patient_id[:8]}_{int(now.timestamp())}_{uuid.uuid4().hex[:6]}"

    record_to_persist = {
        "reconciliation_id": effective_rec_id,
        "owner_user_id": owner_user_id,
        "patient_id": patient_id,
        "reconciled_at": now,
        "current_medications": reconciliation_result["current_medications"],
        "historical_medications": reconciliation_result["historical_medications"],
        "discontinued_medications": reconciliation_result["discontinued_medications"],
        "proposed_medications": reconciliation_result["proposed_medications"],
        "uncertain_medications": reconciliation_result["uncertain_medications"],
        "total_exposures_evaluated": reconciliation_result["total_exposures_evaluated"],
        "total_unique_concepts": reconciliation_result["total_unique_concepts"],
        "all_exposures": all_exposures
    }

    # If synthetic, return in-memory result without polluting production history or graph
    if is_synthetic_run:
        logger.info(f"[Medication Reconciliation Guard] Bypassed production persistence for synthetic reconciliation {effective_rec_id}")
        return record_to_persist

    # 5. Persist authoritative historical snapshot to MongoDB `medication_reconciliation_history`
    try:
        coll = medication_reconciliation_history_collection()
        await coll.insert_one(dict(record_to_persist))
        logger.info(f"[Medication Reconciliation] Persisted historical snapshot {effective_rec_id} for patient {patient_id}")
    except Exception as exc:
        logger.error(f"[Medication Reconciliation] Failed saving snapshot to MongoDB: {exc}")

    # 6. Idempotently update Neo4j MedicationExposure nodes
    try:
        from app.database.neo4j_connection import sync_medication_exposures_to_graph
        await sync_medication_exposures_to_graph(
            owner_user_id=owner_user_id,
            patient_id=patient_id,
            exposures=all_exposures
        )
    except Exception as exc:
        logger.warning(f"[Medication Reconciliation] Neo4j exposure sync notice: {exc}")

    return record_to_persist


async def get_latest_reconciliation(
    owner_user_id: str,
    patient_id: str
) -> Optional[Dict[str, Any]]:
    """
    Retrieves the most recent authoritative reconciliation snapshot for an authenticated patient.
    Strictly scoped to owner_user_id and sanitizes out any legacy misclassified lab biomarkers.
    """
    if not owner_user_id or not patient_id:
        return None
    try:
        coll = medication_reconciliation_history_collection()
        doc = await coll.find_one(
            {"owner_user_id": owner_user_id, "patient_id": patient_id},
            sort=[("reconciled_at", -1)]
        )
        if doc:
            for key in (
                "current_medications",
                "historical_medications",
                "discontinued_medications",
                "proposed_medications",
                "uncertain_medications",
            ):
                items = doc.get(key)
                if isinstance(items, list):
                    doc[key] = [
                        m for m in items
                        if not is_lab_biomarker(
                            str(m.get("standardized_name") or m.get("raw_name") or "")
                        )
                        and is_valid_pharmaceutical_medication(
                            str(m.get("standardized_name") or m.get("raw_name") or ""),
                            rxnorm_code=m.get("rxnorm_code"),
                        )
                    ]
        return doc
    except Exception as exc:
        logger.error(f"[Medication Reconciliation] Error retrieving latest reconciliation: {exc}")
        return None


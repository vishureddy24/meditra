"""
Persistence and Graph Synchronization Service for Phase 5:
MediTra AI Clinical Interaction Intelligence.

Handles:
  1. Authoritative persistence of PatientInteractionAnalysisResult to MongoDB (patient_interaction_analyses).
  2. Standardized, immutable evidence upsert to MongoDB (interaction_evidence) keyed by evidence_id,
     preserving original baseline claims and logging updates into verification_history.
  3. Audit event logging in MongoDB (interaction_audit_logs).
  4. Strict fail-closed isolation barrier preventing synthetic fixtures, unverified contexts,
     and disallowed service accounts from polluting production patient collections or graphs.
  5. Graph synchronization of patient analysis and exposures to Neo4j Aura with error resilience.
  6. Shared concept layer synchronization (:Interaction, :InteractionEvidence, :EvidenceSource).
"""

import hashlib
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple, Union

from app.database.collections import (
    patient_interaction_analyses_collection,
    interaction_evidence_collection,
    interaction_audit_logs_collection,
)
from app.database.neo4j_connection import (
    sync_patient_interaction_analysis_to_graph,
    sync_medication_exposures_to_graph
)
from app.services.medication_safety.schemas import PatientInteractionAnalysisResult

logger = logging.getLogger(__name__)


def is_production_eligible_analysis(
    analysis_data: Dict[str, Any],
    patient_id: str,
    owner_user_id: str
) -> Tuple[bool, str]:
    """
    Enforces a strict fail-closed barrier for production persistence.
    Only returns (True, "") if the analysis carries explicit, unambiguous,
    trusted server-side execution metadata indicating an authentic patient evaluation.
    
    Any missing, None, ambiguous evaluation_context, synthetic marker,
    or service agent identity is immediately rejected.
    """
    if not isinstance(analysis_data, dict):
        return False, "INVALID_PAYLOAD: analysis_data must be a dict"

    # 1. Trusted execution metadata MUST be explicitly "AUTHENTICATED_PATIENT"
    eval_ctx = analysis_data.get("evaluation_context")
    if not eval_ctx or not isinstance(eval_ctx, str):
        return False, "FAIL_CLOSED_NO_EVALUATION_CONTEXT: Missing or non-string evaluation_context"

    clean_ctx = eval_ctx.strip().upper()
    if clean_ctx != "AUTHENTICATED_PATIENT":
        return False, f"FAIL_CLOSED_SYNTHETIC_CONTEXT: evaluation_context '{eval_ctx}' is not AUTHENTICATED_PATIENT"

    # 2. Strict validation of owner_user_id and patient_id
    if not owner_user_id or not isinstance(owner_user_id, str) or not owner_user_id.strip():
        return False, "FAIL_CLOSED_INVALID_OWNER: Missing or empty owner_user_id"

    if not patient_id or not isinstance(patient_id, str) or not patient_id.strip():
        return False, "FAIL_CLOSED_INVALID_PATIENT: Missing or empty patient_id"

    clean_oid = owner_user_id.strip().lower()
    clean_pid = patient_id.strip().lower()

    # Disallow service accounts or pipeline agents from being patient owners
    if clean_oid in ("n8n_pipeline_agent", "system", "anonymous", "service_agent", "admin", "mock_owner", "test_owner"):
        return False, f"FAIL_CLOSED_INVALID_OWNER: Disallowed system/pipeline owner '{owner_user_id}'"

    # String prefix guards as secondary defense-in-depth (cannot bypass, but catches test prefixes)
    disallowed_prefixes = ("synth", "fixture", "test_synth", "mock", "temp_synth")
    if any(clean_pid.startswith(p) for p in disallowed_prefixes):
        return False, f"FAIL_CLOSED_SYNTHETIC_ID: patient_id '{patient_id}' uses synthetic prefix"
    if any(clean_oid.startswith(p) for p in disallowed_prefixes):
        return False, f"FAIL_CLOSED_SYNTHETIC_ID: owner_user_id '{owner_user_id}' uses synthetic prefix"

    # Disallow if synthetic exposures or fixtures payload was injected
    if analysis_data.get("synthetic_exposures") is not None:
        return False, "FAIL_CLOSED_SYNTHETIC_PAYLOAD: synthetic_exposures payload detected"

    return True, ""


def is_synthetic_analysis(analysis_data: Dict[str, Any], patient_id: str, owner_user_id: str) -> bool:
    """
    Evaluates whether an analysis was executed in a synthetic, mock, or test context.
    Fails closed: Any non-production-eligible run is treated as synthetic.
    """
    eligible, _ = is_production_eligible_analysis(analysis_data, patient_id, owner_user_id)
    return not eligible


async def persist_analysis_to_mongo(
    analysis_result: Union[PatientInteractionAnalysisResult, Dict[str, Any]],
    owner_user_id: str,
    patient_id: str
) -> Dict[str, Any]:
    """
    Persists an authentic PatientInteractionAnalysisResult to MongoDB:
      - patient_interaction_analyses (immutable historical snapshot per analysis_id)
      - interaction_evidence (versioned/immutable upsert by evidence_id)
      - interaction_audit_logs (audit entry)

    Strictly blocks synthetic fixtures and unverified execution contexts from production collections.
    """
    if isinstance(analysis_result, PatientInteractionAnalysisResult):
        analysis_data = analysis_result.model_dump()
    else:
        analysis_data = dict(analysis_result)

    # 1. Strict Fail-Closed Barrier Guard Against Synthetic Pollution
    eligible, block_reason = is_production_eligible_analysis(analysis_data, patient_id, owner_user_id)
    if not eligible:
        logger.info(
            f"[Persistence Guard] Blocked non-production analysis ({analysis_data.get('analysis_id')}) "
            f"for patient {patient_id}. Reason: {block_reason}"
        )
        return {
            "persisted": False,
            "blocked": True,
            "reason": block_reason,
            "message": "Synthetic test fixtures and unverified evaluation contexts are strictly prohibited from persisting to production patient collections."
        }

    now = datetime.now(timezone.utc)
    analysis_id = str(analysis_data["analysis_id"])

    # Ensure document ID aligns with analysis_id
    doc = dict(analysis_data)
    doc["_id"] = analysis_id
    doc["owner_user_id"] = owner_user_id
    doc["patient_id"] = patient_id
    doc["persisted_at"] = now
    doc["graph_synced"] = False  # Updated when Neo4j synchronization completes

    # 2. Persist to patient_interaction_analyses
    analyses_coll = patient_interaction_analyses_collection()
    await analyses_coll.replace_one(
        {"_id": analysis_id, "owner_user_id": owner_user_id},
        doc,
        upsert=True
    )

    # 3. Versioned Immutable Upsert of Standardized Evidence into interaction_evidence
    evidence_coll = interaction_evidence_collection()
    evidence_upserted_count = 0

    all_findings = (
        analysis_data.get("ddi_findings", []) +
        analysis_data.get("dfi_findings", []) +
        analysis_data.get("drug_disease_findings", [])
    )

    for finding in all_findings:
        ev = finding.get("evidence")
        if ev and isinstance(ev, dict) and ev.get("evidence_id"):
            eid = str(ev["evidence_id"])
            
            # Content signature for tracking version changes
            val_status = ev.get("validation_status")
            src_status = ev.get("source_record_status")
            clin_status = ev.get("clinical_evidence_status")
            sev = ev.get("clinical_severity")
            qual = ev.get("evidence_quality")
            summary = ev.get("evidence_summary")

            content_sig = hashlib.sha256(
                f"{val_status}|{src_status}|{clin_status}|{sev}|{qual}|{summary}".encode("utf-8")
            ).hexdigest()[:16]

            verification_history_entry = {
                "verification_timestamp": now,
                "analysis_id": analysis_id,
                "owner_user_id": owner_user_id,
                "validation_status": val_status,
                "source_record_status": src_status,
                "clinical_evidence_status": clin_status,
                "clinical_severity": sev,
                "evidence_quality": qual,
                "content_signature": content_sig,
                "evidence_summary": summary
            }

            # Original baseline metadata preserved on initial insert ($setOnInsert)
            initial_baseline_doc = {
                "_id": eid,
                "evidence_id": eid,
                "interaction_id": ev.get("interaction_id"),
                "interaction_type": ev.get("interaction_type"),
                "initial_created_at": now,
                "initial_validation_status": val_status,
                "initial_source_record_status": src_status,
                "initial_clinical_evidence_status": clin_status,
                "initial_clinical_severity": sev,
                "initial_evidence_quality": qual,
                "initial_clinical_claim": ev.get("clinical_claim"),
                "initial_evidence_summary": summary,
                "source_organization": ev.get("source_organization"),
                "source_name": ev.get("source_name"),
                "source_identifier": ev.get("source_identifier"),
                "source_url": ev.get("source_url"),
                "source_publication_date": ev.get("source_publication_date"),
                "mechanism": ev.get("mechanism"),
                "clinical_effect": ev.get("clinical_effect"),
                "clinical_management": ev.get("clinical_management"),
            }

            # Execute versioned immutable upsert
            await evidence_coll.update_one(
                {"evidence_id": eid},
                {
                    "$setOnInsert": initial_baseline_doc,
                    "$set": {
                        "last_verified_at": now,
                        "latest_validation_status": val_status,
                        "latest_source_record_status": src_status,
                        "latest_clinical_evidence_status": clin_status,
                        "latest_clinical_severity": sev,
                        "latest_evidence_quality": qual,
                        "latest_content_signature": content_sig,
                        "latest_evidence_summary": summary,
                        # Standard access fields kept current without destroying initial fields
                        "validation_status": val_status,
                        "source_record_status": src_status,
                        "clinical_evidence_status": clin_status,
                        "clinical_severity": sev,
                        "evidence_quality": qual,
                        "evidence_summary": summary,
                    },
                    "$push": {
                        "verification_history": {
                            "$each": [verification_history_entry],
                            "$slice": -50  # Retain latest 50 verification entries
                        }
                    }
                },
                upsert=True
            )
            evidence_upserted_count += 1

    # 4. Log Event in interaction_audit_logs
    audit_coll = interaction_audit_logs_collection()
    log_doc = {
        "log_id": str(uuid.uuid4()),
        "owner_user_id": owner_user_id,
        "patient_id": patient_id,
        "action": "PATIENT_INTERACTION_ANALYSIS_PERSISTED",
        "analysis_id": analysis_id,
        "determinism_hash": analysis_data.get("determinism_hash"),
        "timestamp": now,
        "findings_count": {
            "ddi": len(analysis_data.get("ddi_findings", [])),
            "dfi": len(analysis_data.get("dfi_findings", [])),
            "drug_disease": len(analysis_data.get("drug_disease_findings", [])),
            "total_active": analysis_data.get("total_active_interactions_detected", 0)
        },
        "evidence_upserted_count": evidence_upserted_count,
        "status": "SUCCESS"
    }
    await audit_coll.insert_one(log_doc)

    logger.info(
        f"[MongoDB Persistence] Persisted analysis {analysis_id} for patient {patient_id} "
        f"({evidence_upserted_count} evidence records upserted)"
    )

    return {
        "persisted": True,
        "blocked": False,
        "analysis_id": analysis_id,
        "evidence_upserted_count": evidence_upserted_count,
        "persisted_at": now.isoformat()
    }


async def sync_analysis_to_neo4j(
    analysis_result: Union[PatientInteractionAnalysisResult, Dict[str, Any]],
    owner_user_id: str,
    patient_id: str
) -> Dict[str, Any]:
    """
    Synchronizes patient analysis and shared concept layers to Neo4j.
    """
    if isinstance(analysis_result, PatientInteractionAnalysisResult):
        analysis_data = analysis_result.model_dump()
    else:
        analysis_data = dict(analysis_result)

    return await sync_patient_interaction_analysis_to_graph(
        owner_user_id=owner_user_id,
        patient_id=patient_id,
        analysis_data=analysis_data
    )


async def persist_and_sync_analysis(
    analysis_result: Union[PatientInteractionAnalysisResult, Dict[str, Any]],
    owner_user_id: str,
    patient_id: str
) -> Dict[str, Any]:
    """
    Orchestrates authoritative dual-database persistence:
      1. MongoDB patient_interaction_analyses + interaction_evidence + interaction_audit_logs.
      2. Neo4j (:PatientInteractionAnalysis) graph synchronization.

    If Neo4j sync fails, it accurately logs the error and does NOT record graph_synced: True.
    """
    mongo_res = await persist_analysis_to_mongo(
        analysis_result=analysis_result,
        owner_user_id=owner_user_id,
        patient_id=patient_id
    )

    # If synthetic or unverified, block graph sync as well to protect patient graph
    if mongo_res.get("blocked"):
        return {
            "success": True,
            "persisted_mongo": False,
            "synced_neo4j": False,
            "blocked": True,
            "reason": mongo_res.get("reason"),
            "message": mongo_res.get("message")
        }

    aid = getattr(analysis_result, "analysis_id", None) or (analysis_result.get("analysis_id") if isinstance(analysis_result, dict) else None)
    now = datetime.now(timezone.utc)
    audit_coll = interaction_audit_logs_collection()
    analyses_coll = patient_interaction_analyses_collection()

    try:
        graph_res = await sync_analysis_to_neo4j(
            analysis_result=analysis_result,
            owner_user_id=owner_user_id,
            patient_id=patient_id
        )

        synced = bool(graph_res.get("synced", False))
        if synced:
            # Update graph_synced flag in MongoDB record
            await analyses_coll.update_one(
                {"_id": aid, "owner_user_id": owner_user_id},
                {"$set": {"graph_synced": True, "graph_synced_at": now}}
            )
            # Log successful graph sync audit
            await audit_coll.insert_one({
                "log_id": str(uuid.uuid4()),
                "owner_user_id": owner_user_id,
                "patient_id": patient_id,
                "action": "PATIENT_INTERACTION_ANALYSIS_GRAPH_SYNCED",
                "analysis_id": aid,
                "timestamp": now,
                "status": "SUCCESS"
            })
        else:
            # Graph sync returned failure without throwing
            err_msg = graph_res.get("error") or graph_res.get("reason") or "Unknown graph sync failure"
            await analyses_coll.update_one(
                {"_id": aid, "owner_user_id": owner_user_id},
                {"$set": {"graph_synced": False, "graph_sync_error": err_msg}}
            )
            await audit_coll.insert_one({
                "log_id": str(uuid.uuid4()),
                "owner_user_id": owner_user_id,
                "patient_id": patient_id,
                "action": "PATIENT_INTERACTION_ANALYSIS_GRAPH_SYNC_FAILED",
                "analysis_id": aid,
                "error": err_msg,
                "timestamp": now,
                "status": "FAILED"
            })

        return {
            "success": True,
            "persisted_mongo": mongo_res.get("persisted", False),
            "synced_neo4j": synced,
            "analysis_id": aid,
            "mongo_details": mongo_res,
            "neo4j_details": graph_res
        }

    except Exception as exc:
        logger.exception(f"[Graph Sync Error] Exception during Neo4j synchronization for analysis {aid}: {exc}")
        # Accurately reflect failure in MongoDB and audit logs
        await analyses_coll.update_one(
            {"_id": aid, "owner_user_id": owner_user_id},
            {"$set": {"graph_synced": False, "graph_sync_error": str(exc)}}
        )
        await audit_coll.insert_one({
            "log_id": str(uuid.uuid4()),
            "owner_user_id": owner_user_id,
            "patient_id": patient_id,
            "action": "PATIENT_INTERACTION_ANALYSIS_GRAPH_SYNC_FAILED",
            "analysis_id": aid,
            "error": str(exc),
            "timestamp": now,
            "status": "FAILED"
        })

        return {
            "success": True,
            "persisted_mongo": mongo_res.get("persisted", False),
            "synced_neo4j": False,
            "analysis_id": aid,
            "mongo_details": mongo_res,
            "neo4j_details": {"synced": False, "error": str(exc)}
        }


async def get_latest_persisted_analysis(
    owner_user_id: str,
    patient_id: str
) -> Optional[Dict[str, Any]]:
    """
    Retrieves the most recent persisted interaction analysis for a patient,
    strictly scoped by owner_user_id.
    """
    coll = patient_interaction_analyses_collection()
    doc = await coll.find_one(
        {"owner_user_id": owner_user_id, "patient_id": patient_id},
        sort=[("analysis_timestamp", -1)]
    )
    if doc:
        doc["_id"] = str(doc["_id"])
        if isinstance(doc.get("persisted_at"), datetime):
            doc["persisted_at"] = doc["persisted_at"].isoformat()
    return doc


async def get_persisted_analysis_by_id(
    analysis_id: str,
    owner_user_id: str
) -> Optional[Dict[str, Any]]:
    """
    Retrieves a specific historical analysis by analysis_id with owner_user_id security check.
    """
    coll = patient_interaction_analyses_collection()
    doc = await coll.find_one({"_id": analysis_id, "owner_user_id": owner_user_id})
    if doc:
        doc["_id"] = str(doc["_id"])
        if isinstance(doc.get("persisted_at"), datetime):
            doc["persisted_at"] = doc["persisted_at"].isoformat()
    return doc

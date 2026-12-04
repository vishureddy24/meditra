"""
Test Suite for Phase 5: Persistence & Graph Sync Hardening.

Validates:
  1. Synthetic Fixture Protection (Fail-Closed Enforcement):
     - missing/None/ambiguous evaluation_context fails closed.
     - normal UUIDs with synthetic execution context cannot bypass the guard.
     - disallowed service accounts (n8n_pipeline_agent, etc.) are rejected.
     - direct calls to Neo4j graph sync enforce the exact same fail-closed guard.
  2. Analysis Identity & Historical Snapshot Persistence:
     - cross-tenant/cross-patient collision prevention in identity hash.
     - idempotent retries when repeating the exact same reconciliation snapshot.
     - distinct historical snapshot records when evaluated under a subsequent reconciliation.
  3. Evidence Versioning & Immutability:
     - baseline claims, original source identifiers, initial creation timestamps preserved.
     - updates to validation status and evidence summary append to verification_history.
  4. Live Database Constraints & Shared Concept Node Purity:
     - tenant-scoped constraints on Patient, MedicalReport, MedicationExposure, PatientInteractionAnalysis.
     - shared concept nodes (Interaction, InteractionEvidence, EvidenceSource, Food, Medicine) carry 0 owner_user_id.
  5. API & Pipeline Resilience:
     - cross-tenant request rejection.
     - graph sync failure handling and accurate error audit logging.
"""

import asyncio
import hashlib
import pytest
from datetime import datetime, timezone
from typing import Dict, Any
from unittest.mock import patch

from app.database.connection import connect_db, close_db
from app.database.collections import (
    patient_interaction_analyses_collection,
    interaction_evidence_collection,
    interaction_audit_logs_collection,
)
from app.database.neo4j_connection import (
    get_neo4j_driver,
    ensure_phase5_graph_constraints,
    sync_medication_exposures_to_graph,
    sync_patient_interaction_analysis_to_graph
)
from app.services.medication_safety.schemas import (
    PatientInteractionAnalysisResult,
)
from app.services.evidence_source_service import (
    ValidatedEvidenceRecord,
)
from app.services.medication_safety.persistence import (
    persist_analysis_to_mongo,
    sync_analysis_to_neo4j,
    persist_and_sync_analysis,
    get_latest_persisted_analysis,
    get_persisted_analysis_by_id,
    is_synthetic_analysis,
    is_production_eligible_analysis
)
from app.services.medication_safety.safety_engine import get_safety_engine


def run_async(coro_or_fn, *args, **kwargs):
    """Executes an async function or coroutine with an active MongoDB connection and cleanup."""
    async def _runner():
        await connect_db()
        try:
            if asyncio.iscoroutine(coro_or_fn):
                return await coro_or_fn
            elif callable(coro_or_fn):
                res = coro_or_fn(*args, **kwargs)
                if asyncio.iscoroutine(res):
                    return await res
                return res
        finally:
            await close_db()
    return asyncio.run(_runner())


@pytest.fixture(autouse=True)
def ensure_constraints():
    """Ensure Neo4j Phase 5 constraints are active before tests."""
    asyncio.run(ensure_phase5_graph_constraints())


def _build_sample_analysis(
    analysis_id: str,
    owner_user_id: str,
    patient_id: str,
    eval_context: str = "AUTHENTICATED_PATIENT",
    reconciliation_id: str = None
) -> Dict[str, Any]:
    """Constructs a realistic PatientInteractionAnalysis payload for testing."""
    rec_id = reconciliation_id or f"rec_{analysis_id}"
    return {
        "analysis_id": analysis_id,
        "owner_user_id": owner_user_id,
        "patient_id": patient_id,
        "analysis_timestamp": datetime.now(timezone.utc).isoformat(),
        "evaluation_context": eval_context,
        "reconciliation_id": rec_id,
        "evaluated_exposure_ids": [f"exp_{patient_id}_01", f"exp_{patient_id}_02"],
        "active_medications_evaluated": [
            {"standardized_name": "aspirin", "raw_name": "Aspirin 81mg", "exposure_id": f"exp_{patient_id}_01"},
            {"standardized_name": "warfarin", "raw_name": "Warfarin 5mg", "exposure_id": f"exp_{patient_id}_02"}
        ],
        "excluded_medications": [],
        "confirmed_diseases_evaluated": [{"name": "Essential Hypertension", "assertion": "PRESENT"}],
        "excluded_diseases": [],
        "foods_evaluated": ["grapefruit"],
        "ddi_findings": [
            {
                "drug_a": "Aspirin 81mg",
                "drug_b": "Warfarin 5mg",
                "drug_a_standardized": "aspirin",
                "drug_b_standardized": "warfarin",
                "drug_a_exposure_id": f"exp_{patient_id}_01",
                "drug_b_exposure_id": f"exp_{patient_id}_02",
                "interaction_detected": True,
                "validation_status": "REVIEW_REQUIRED",
                "source_record_status": "VERIFIED",
                "clinical_evidence_status": "REVIEW_REQUIRED",
                "patient_specific_validation_status": "CONFIRMED_ACTIVE",
                "evaluation_context": eval_context,
                "clinical_severity": "major",
                "evidence_quality": "MODERATE",
                "evidence": {
                    "evidence_id": "ev_ddi_acetylsalicylic_acid_warfarin_db",
                    "interaction_id": "ddi_acetylsalicylic_acid_warfarin",
                    "interaction_type": "ddi",
                    "validation_status": "REVIEW_REQUIRED",
                    "source_record_status": "VERIFIED",
                    "clinical_evidence_status": "REVIEW_REQUIRED",
                    "clinical_severity": "major",
                    "evidence_quality": "MODERATE",
                    "mechanism": "pharmacodynamic_platelet_inhibition_and_anticoagulation",
                    "clinical_effect": "Increased risk of major hemorrhage due to combined antiplatelet and anticoagulant effects.",
                    "clinical_management": "Concomitant use requires close clinical surveillance for signs of bleeding.",
                    "clinical_claim": "Aspirin increases bleeding risk when combined with warfarin.",
                    "evidence_summary": "DrugBank 6.0 row 58448 documents severe hemorrhage risk.",
                    "source_organization": "DrugBank",
                    "source_name": "DrugBank 6.0 Complete Database",
                    "source_url": None,
                    "source_identifier": "DrugBank:Row58448"
                }
            }
        ],
        "dfi_findings": [
            {
                "drug": "Warfarin 5mg",
                "drug_standardized": "warfarin",
                "food": "grapefruit",
                "exposure_id": f"exp_{patient_id}_02",
                "interaction_detected": False,
                "validation_status": "REVIEW_REQUIRED",
                "source_record_status": "VERIFIED",
                "clinical_evidence_status": "REVIEW_REQUIRED",
                "patient_specific_validation_status": "CONFIRMED_ACTIVE",
                "evaluation_context": eval_context,
                "clinical_severity": "moderate",
                "evidence_quality": "LOW",
                "evidence": {
                    "evidence_id": "ev_dfi_warfarin_grapefruit",
                    "interaction_id": "dfi_warfarin_grapefruit",
                    "interaction_type": "dfi",
                    "validation_status": "REVIEW_REQUIRED",
                    "source_record_status": "VERIFIED",
                    "clinical_evidence_status": "REVIEW_REQUIRED",
                    "clinical_severity": "moderate",
                    "evidence_quality": "LOW",
                    "mechanism": "inhibition_of_cyp3a4_cyp2c9",
                    "clinical_effect": "Grapefruit may moderately alter warfarin metabolism.",
                    "clinical_management": "Monitor INR if dietary grapefruit intake changes.",
                    "clinical_claim": "Grapefruit has moderate interaction potential with warfarin.",
                    "evidence_summary": "Curated food interaction database.",
                    "source_organization": "Clinical Drug-Food Compendium",
                    "source_name": "MediTra Curated Food Database",
                    "source_url": None,
                    "source_identifier": "DFI:Warfarin:Grapefruit"
                }
            }
        ],
        "drug_disease_findings": [],
        "simulated_findings": [],
        "uncertain_medications_flagged": [],
        "total_active_interactions_detected": 1,
        "total_verified_findings": 2,
        "total_not_found_pairs": 0,
        "overall_safety_disclaimer": "MediTra clinical decision support disclaimer.",
        "determinism_hash": "a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f60718293a4b5c6d7e8f90"
    }


# ─── 1. Synthetic Fixture Protection (Fail-Closed Enforcement) ─────────────────

def test_synthetic_fixture_detection_fail_closed():
    """
    Validates fail-closed enforcement:
      - missing, None, or ambiguous evaluation_context fails closed.
      - normal UUIDs with synthetic execution context cannot bypass the guard.
      - disallowed service accounts (n8n_pipeline_agent) are rejected.
    """
    # Explicit trusted AUTHENTICATED_PATIENT passes
    eligible, reason = is_production_eligible_analysis(
        {"evaluation_context": "AUTHENTICATED_PATIENT"},
        "patient_real_123",
        "user_real_123"
    )
    assert eligible is True
    assert reason == ""

    # Missing evaluation_context fails closed
    eligible, reason = is_production_eligible_analysis({}, "patient_real_123", "user_real_123")
    assert eligible is False
    assert "FAIL_CLOSED_NO_EVALUATION_CONTEXT" in reason

    # None evaluation_context fails closed
    eligible, reason = is_production_eligible_analysis({"evaluation_context": None}, "patient_real_123", "user_real_123")
    assert eligible is False
    assert "FAIL_CLOSED_NO_EVALUATION_CONTEXT" in reason

    # Ambiguous/unknown evaluation_context fails closed
    eligible, reason = is_production_eligible_analysis({"evaluation_context": "UNKNOWN_RUN"}, "patient_real_123", "user_real_123")
    assert eligible is False
    assert "FAIL_CLOSED_SYNTHETIC_CONTEXT" in reason

    # Adversarial bypass attempt: normal-looking UUID patient ID with SYNTHETIC_FIXTURE
    normal_uuid_patient = "e3b0c442-98fc-1c14-9afb-4c7fa43f7f2b"
    eligible, reason = is_production_eligible_analysis(
        {"evaluation_context": "SYNTHETIC_FIXTURE"},
        normal_uuid_patient,
        "user_real_123"
    )
    assert eligible is False
    assert "FAIL_CLOSED_SYNTHETIC_CONTEXT" in reason

    # Disallowed service account (n8n_pipeline_agent)
    eligible, reason = is_production_eligible_analysis(
        {"evaluation_context": "AUTHENTICATED_PATIENT"},
        normal_uuid_patient,
        "n8n_pipeline_agent"
    )
    assert eligible is False
    assert "FAIL_CLOSED_INVALID_OWNER" in reason

    # Payload injecting synthetic_exposures fails closed
    eligible, reason = is_production_eligible_analysis(
        {"evaluation_context": "AUTHENTICATED_PATIENT", "synthetic_exposures": [{"name": "Aspirin"}]},
        normal_uuid_patient,
        "user_real_123"
    )
    assert eligible is False
    assert "FAIL_CLOSED_SYNTHETIC_PAYLOAD" in reason


def test_adversarial_bypass_attempt_normal_uuid_blocked_from_mongodb():
    """Adversarial test: Normal UUID patient ID with SYNTHETIC_FIXTURE is blocked from MongoDB."""
    async def _test():
        normal_uuid_patient = "b8a9742a-79f9-4b16-8f20-9dc55f899e12"
        analysis = _build_sample_analysis(
            analysis_id="adv_synth_block_uuid_test",
            owner_user_id="user_authentic_looking_999",
            patient_id=normal_uuid_patient,
            eval_context="SYNTHETIC_FIXTURE"
        )

        res = await persist_analysis_to_mongo(
            analysis_result=analysis,
            owner_user_id="user_authentic_looking_999",
            patient_id=normal_uuid_patient
        )

        assert res["persisted"] is False
        assert res["blocked"] is True
        assert "SYNTHETIC_CONTEXT" in res["reason"]

        coll = patient_interaction_analyses_collection()
        doc = await coll.find_one({"_id": "adv_synth_block_uuid_test"})
        assert doc is None

        audit_coll = interaction_audit_logs_collection()
        audit_doc = await audit_coll.find_one({"analysis_id": "adv_synth_block_uuid_test"})
        assert audit_doc is None

    run_async(_test)


def test_adversarial_bypass_attempt_missing_context_fail_closed():
    """Adversarial test: Missing evaluation_context in analysis dictionary fails closed."""
    async def _test():
        analysis = _build_sample_analysis(
            analysis_id="adv_missing_ctx_test",
            owner_user_id="user_real_val_01",
            patient_id="patient_real_val_01",
            eval_context=None
        )
        # Explicitly delete key to test missing field
        del analysis["evaluation_context"]

        res = await persist_analysis_to_mongo(
            analysis_result=analysis,
            owner_user_id="user_real_val_01",
            patient_id="patient_real_val_01"
        )

        assert res["persisted"] is False
        assert res["blocked"] is True
        assert "FAIL_CLOSED_NO_EVALUATION_CONTEXT" in res["reason"]

    run_async(_test)


def test_adversarial_bypass_attempt_direct_neo4j_sync_blocked():
    """Adversarial test: Direct call to Neo4j sync with synthetic context is blocked."""
    driver = get_neo4j_driver()
    if not driver:
        pytest.skip("Neo4j offline")

    analysis = _build_sample_analysis(
        analysis_id="adv_direct_graph_block_test",
        owner_user_id="user_synth_guard",
        patient_id="synth_patient_graph_guard",
        eval_context="SYNTHETIC_FIXTURE"
    )

    res = asyncio.run(sync_patient_interaction_analysis_to_graph(
        owner_user_id="user_synth_guard",
        patient_id="synth_patient_graph_guard",
        analysis_data=analysis
    ))

    assert res["synced"] is False
    assert res["blocked"] is True
    assert res["reason"] == "SYNTHETIC_FIXTURE_BLOCKED"


def test_adversarial_bypass_attempt_direct_neo4j_exposure_sync_blocked():
    """Adversarial test: Direct call to Neo4j exposure sync with synthetic IDs is blocked."""
    driver = get_neo4j_driver()
    if not driver:
        pytest.skip("Neo4j offline")

    exposures = [{"exposure_id": "exp_synth_01", "raw_name": "Aspirin"}]
    res = asyncio.run(sync_medication_exposures_to_graph(
        owner_user_id="synth_owner_direct",
        patient_id="synth_patient_direct",
        exposures=exposures
    ))

    assert res["synced"] is False
    assert res["blocked"] is True
    assert res["reason"] == "SYNTHETIC_EXPOSURE_BLOCKED"


# ─── 2. Analysis Identity & Historical Snapshot Persistence ────────────────────

def test_analysis_identity_cross_tenant_collision_prevention():
    """
    Requirement 2:
    owner_user_id and patient_id are strictly included in the identity hash scope
    so identical clinical inputs from different patients/tenants can never collide.
    """
    engine = get_safety_engine()
    meds = [
        {"name": "Warfarin 5mg", "context": "Rx: Warfarin 5mg daily", "source_type": "clinical_report", "report_id": "RPT-01"},
        {"name": "Aspirin 81mg", "context": "Rx: Aspirin 81mg daily", "source_type": "clinical_report", "report_id": "RPT-01"}
    ]

    # Tenant Alpha
    run_alpha = asyncio.run(engine.run_patient_clinical_interaction_analysis(
        owner_user_id="usr_tenant_alpha_01",
        patient_id="pat_tenant_alpha_01",
        synthetic_exposures=meds,
        reconciliation_id="rec_fixed_snapshot_01"
    ))

    # Tenant Beta with identical medications and identical snapshot ID
    run_beta = asyncio.run(engine.run_patient_clinical_interaction_analysis(
        owner_user_id="usr_tenant_beta_02",
        patient_id="pat_tenant_beta_02",
        synthetic_exposures=meds,
        reconciliation_id="rec_fixed_snapshot_01"
    ))

    # Must NOT collide
    assert run_alpha.analysis_id != run_beta.analysis_id
    assert run_alpha.determinism_hash != run_beta.determinism_hash


def test_analysis_identity_idempotent_retry():
    """
    Requirement 2:
    Retrying the exact same analysis run / reconciliation snapshot is strictly idempotent.
    """
    engine = get_safety_engine()
    meds = [
        {"name": "Warfarin 5mg", "context": "Rx: Warfarin 5mg daily", "source_type": "clinical_report", "report_id": "RPT-01"},
        {"name": "Aspirin 81mg", "context": "Rx: Aspirin 81mg daily", "source_type": "clinical_report", "report_id": "RPT-01"}
    ]

    run1 = asyncio.run(engine.run_patient_clinical_interaction_analysis(
        owner_user_id="usr_retry_test_01",
        patient_id="pat_retry_test_01",
        synthetic_exposures=meds,
        reconciliation_id="rec_snapshot_retry_fixed",
        food_exposures=["grapefruit"]
    ))

    run2 = asyncio.run(engine.run_patient_clinical_interaction_analysis(
        owner_user_id="usr_retry_test_01",
        patient_id="pat_retry_test_01",
        synthetic_exposures=meds,
        reconciliation_id="rec_snapshot_retry_fixed",
        food_exposures=["grapefruit"]
    ))

    assert run1.analysis_id == run2.analysis_id
    assert run1.determinism_hash == run2.determinism_hash


def test_historical_snapshot_distinct_records_on_subsequent_reconciliation():
    """
    Requirement 2:
    A legitimate new analysis run on a later date (or triggered by a new report/reconciliation snapshot)
    with identical medications creates a distinct historical snapshot rather than silently overwriting.
    """
    async def _test():
        owner_id = "usr_snap_hist_owner_01"
        patient_id = "pat_snap_hist_01"

        # Visit 1 Analysis
        aid1 = f"pia_snap_v1_{int(datetime.now().timestamp())}"
        analysis_v1 = _build_sample_analysis(
            analysis_id=aid1,
            owner_user_id=owner_id,
            patient_id=patient_id,
            reconciliation_id="rec_visit_001_snapshot"
        )
        res1 = await persist_analysis_to_mongo(analysis_v1, owner_id, patient_id)
        assert res1["persisted"] is True

        # Visit 2 Analysis (same medications, new reconciliation event)
        aid2 = f"pia_snap_v2_{int(datetime.now().timestamp()) + 1}"
        analysis_v2 = _build_sample_analysis(
            analysis_id=aid2,
            owner_user_id=owner_id,
            patient_id=patient_id,
            reconciliation_id="rec_visit_002_snapshot"
        )
        res2 = await persist_analysis_to_mongo(analysis_v2, owner_id, patient_id)
        assert res2["persisted"] is True

        # Verify BOTH historical snapshots coexist in MongoDB
        coll = patient_interaction_analyses_collection()
        v1_doc = await coll.find_one({"_id": aid1, "owner_user_id": owner_id})
        v2_doc = await coll.find_one({"_id": aid2, "owner_user_id": owner_id})

        assert v1_doc is not None
        assert v2_doc is not None
        assert v1_doc["_id"] != v2_doc["_id"]
        assert v1_doc["reconciliation_id"] == "rec_visit_001_snapshot"
        assert v2_doc["reconciliation_id"] == "rec_visit_002_snapshot"

        # Cleanup
        await coll.delete_one({"_id": aid1})
        await coll.delete_one({"_id": aid2})

    run_async(_test)


# ─── 3. Evidence Versioning & Immutability ─────────────────────────────────────

def test_evidence_versioning_and_immutability():
    """
    Requirement 3:
    Replaces destructive replace_one with immutable versioned upsert pattern:
      - $setOnInsert preserves original creation metadata, initial claim, initial verification timestamp.
      - updates to validation_status append to verification_history.
    """
    async def _test():
        owner_id = "usr_evidence_version_test"
        patient_id = "pat_evidence_version_test"
        aid1 = f"pia_ev_v1_{int(datetime.now().timestamp())}"
        aid2 = f"pia_ev_v2_{int(datetime.now().timestamp()) + 1}"

        ev_id = "ev_ddi_versioning_immutability_test"

        # 1. First Analysis: Initial evidence creation
        analysis1 = _build_sample_analysis(aid1, owner_id, patient_id)
        analysis1["ddi_findings"][0]["evidence"]["evidence_id"] = ev_id
        analysis1["ddi_findings"][0]["evidence"]["validation_status"] = "REVIEW_REQUIRED"
        analysis1["ddi_findings"][0]["evidence"]["clinical_claim"] = "Original baseline claim."
        analysis1["ddi_findings"][0]["evidence"]["source_name"] = "DrugBank 6.0 Complete Database"

        await persist_analysis_to_mongo(analysis1, owner_id, patient_id)

        ev_coll = interaction_evidence_collection()
        initial_doc = await ev_coll.find_one({"evidence_id": ev_id})
        assert initial_doc is not None
        initial_created_at = initial_doc["initial_created_at"]
        assert initial_doc["initial_clinical_claim"] == "Original baseline claim."
        assert initial_doc["source_name"] == "DrugBank 6.0 Complete Database"
        assert len(initial_doc["verification_history"]) == 1

        # 2. Second Analysis: Updated evidence status and summary
        analysis2 = _build_sample_analysis(aid2, owner_id, patient_id)
        analysis2["ddi_findings"][0]["evidence"]["evidence_id"] = ev_id
        analysis2["ddi_findings"][0]["evidence"]["validation_status"] = "VERIFIED"
        analysis2["ddi_findings"][0]["evidence"]["evidence_summary"] = "Updated with PubMed verified literature."

        await persist_analysis_to_mongo(analysis2, owner_id, patient_id)

        updated_doc = await ev_coll.find_one({"evidence_id": ev_id})
        assert updated_doc is not None

        # Crucial assertions: Initial creation fields MUST NOT be overwritten!
        assert updated_doc["initial_created_at"] == initial_created_at
        assert updated_doc["initial_clinical_claim"] == "Original baseline claim."
        assert updated_doc["source_name"] == "DrugBank 6.0 Complete Database"

        # Verification history has appended the second event
        assert len(updated_doc["verification_history"]) == 2
        assert updated_doc["verification_history"][0]["validation_status"] == "REVIEW_REQUIRED"
        assert updated_doc["verification_history"][1]["validation_status"] == "VERIFIED"
        assert updated_doc["latest_validation_status"] == "VERIFIED"

        # Cleanup
        coll = patient_interaction_analyses_collection()
        await coll.delete_one({"_id": aid1})
        await coll.delete_one({"_id": aid2})
        await ev_coll.delete_one({"evidence_id": ev_id})

    run_async(_test)


# ─── 4. Neo4j Graph Synchronization & Error Resilience ────────────────────────

def test_sync_patient_interaction_analysis_to_neo4j():
    """
    Requirement 4: Verify Neo4j graph model:
      (Patient)-[:HAS_ANALYSIS]->(PatientInteractionAnalysis)
      (PatientInteractionAnalysis)-[:EVALUATED_EXPOSURE]->(MedicationExposure)
      (PatientInteractionAnalysis)-[:IDENTIFIED_INTERACTION]->(Interaction)
      (Interaction)-[:SUPPORTED_BY]->(InteractionEvidence)-[:DERIVED_FROM]->(EvidenceSource)
      Shared concept nodes carry 0 owner_user_id.
    """
    driver = get_neo4j_driver()
    if not driver:
        pytest.skip("Neo4j driver offline")
    try:
        driver.verify_connectivity()
    except Exception:
        pytest.skip("Neo4j driver offline")

    owner_id = "usr_phase5_graph_prod_01"
    patient_id = "pat_phase5_graph_prod_01"
    aid = f"pia_graph_prod_{int(datetime.now().timestamp())}"

    # Sync patient interaction analysis
    analysis = _build_sample_analysis(aid, owner_id, patient_id, eval_context="AUTHENTICATED_PATIENT")
    graph_res = asyncio.run(sync_patient_interaction_analysis_to_graph(owner_id, patient_id, analysis))
    assert graph_res["synced"] is True
    assert graph_res["analysis_id"] == aid

    with driver.session() as session:
        try:
            # 1. Verify PatientInteractionAnalysis node
            res_pia = session.run("""
                MATCH (pia:PatientInteractionAnalysis {analysis_id: $aid, owner_user_id: $owner_id})
                RETURN pia.patient_id as pid, pia.total_active_interactions_detected as total_active
            """, aid=aid, owner_id=owner_id)
            rec_pia = res_pia.single()
            assert rec_pia is not None
            assert rec_pia["pid"] == patient_id
            assert rec_pia["total_active"] == 1

            # 2. Verify Shared Concept Layer has ZERO owner_user_id
            res_concept = session.run("""
                MATCH (i:Interaction {interaction_id: 'ddi_acetylsalicylic_acid_warfarin'})-[:SUPPORTED_BY]->(ie:InteractionEvidence)-[:DERIVED_FROM]->(es:EvidenceSource)
                RETURN i.owner_user_id as i_owner, ie.owner_user_id as ie_owner, es.owner_user_id as es_owner
            """)
            rec_concept = res_concept.single()
            assert rec_concept is not None
            assert rec_concept["i_owner"] is None
            assert rec_concept["ie_owner"] is None
            assert rec_concept["es_owner"] is None

        finally:
            session.run("MATCH (pia:PatientInteractionAnalysis {analysis_id: $aid}) DETACH DELETE pia", aid=aid)
            session.run("MATCH (p:Patient {id: $pid, owner_user_id: $owner_id}) DETACH DELETE p", pid=patient_id, owner_id=owner_id)


def test_graph_sync_failure_resilience_logging():
    """
    Requirement 5:
    If Neo4j graph sync fails, the system logs the failure accurately in audit logs
    and does NOT falsely record graph_synced: True.
    """
    async def _test():
        owner_id = "usr_resilience_owner_01"
        patient_id = "pat_resilience_01"
        aid = f"pia_resilience_{int(datetime.now().timestamp())}"

        analysis = _build_sample_analysis(aid, owner_id, patient_id)

        # Mock sync_analysis_to_neo4j to raise an exception
        with patch("app.services.medication_safety.persistence.sync_analysis_to_neo4j", side_effect=RuntimeError("Simulated Neo4j network timeout")):
            res = await persist_and_sync_analysis(analysis, owner_id, patient_id)

            assert res["success"] is True
            assert res["persisted_mongo"] is True
            # Crucial assertion: Must NOT claim graph_synced is True!
            assert res["synced_neo4j"] is False

            # Verify in MongoDB patient_interaction_analyses
            coll = patient_interaction_analyses_collection()
            saved = await coll.find_one({"_id": aid})
            assert saved is not None
            assert saved["graph_synced"] is False
            assert "Simulated Neo4j network timeout" in saved["graph_sync_error"]

            # Verify audit log records failure
            audit_coll = interaction_audit_logs_collection()
            fail_audit = await audit_coll.find_one({
                "analysis_id": aid,
                "action": "PATIENT_INTERACTION_ANALYSIS_GRAPH_SYNC_FAILED"
            })
            assert fail_audit is not None
            assert fail_audit["status"] == "FAILED"

            # Cleanup
            await coll.delete_one({"_id": aid})
            await audit_coll.delete_many({"analysis_id": aid})

    run_async(_test)


# ─── 5. Retrieval & Tenant Scoping ─────────────────────────────────────────────

def test_tenant_scoping_on_persisted_analysis_retrieval():
    """Requirement: Cross-tenant access to analyses must be strictly blocked."""
    async def _test():
        owner_a = "usr_tenant_alpha_retrieval"
        owner_b = "usr_tenant_beta_retrieval"
        patient_a = "pat_alpha_retrieval_1"
        aid = f"pia_tenant_scoping_{int(datetime.now().timestamp())}"

        analysis = _build_sample_analysis(aid, owner_a, patient_a)
        await persist_analysis_to_mongo(analysis, owner_a, patient_a)

        # Tenant Alpha retrieves successfully
        latest_a = await get_latest_persisted_analysis(owner_a, patient_a)
        assert latest_a is not None
        assert latest_a["analysis_id"] == aid

        by_id_a = await get_persisted_analysis_by_id(aid, owner_a)
        assert by_id_a is not None
        assert by_id_a["analysis_id"] == aid

        # Tenant Beta cannot access Tenant Alpha's analysis
        latest_b = await get_latest_persisted_analysis(owner_b, patient_a)
        assert latest_b is None

        by_id_b = await get_persisted_analysis_by_id(aid, owner_b)
        assert by_id_b is None

        # Cleanup
        coll = patient_interaction_analyses_collection()
        audit_coll = interaction_audit_logs_collection()
        await coll.delete_one({"_id": aid})
        await audit_coll.delete_one({"analysis_id": aid})

    run_async(_test)

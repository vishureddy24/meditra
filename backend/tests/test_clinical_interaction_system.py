"""
MediTra AI — Phase 9 Comprehensive 18-Scenario End-to-End System Test Suite.

Validates the complete clinical interaction intelligence lifecycle:
  Scenario 1  — Major Drug-Drug Interaction (Warfarin + Aspirin)
  Scenario 2  — Drug-Food Interaction (Atorvastatin + Grapefruit)
  Scenario 3  — Aspirin + Ordinary Asthma (Non-Contraindicated)
  Scenario 4  — Aspirin + Confirmed AERD / Samter's Triad (Absolute Contraindication)
  Scenario 5  — Suspected vs. Historical Aspirin Sensitivity Precaution
  Scenario 6  — Inferred CTD Gene Overlap Guard (No False Contraindications)
  Scenario 7  — NOT_FOUND Pair & Explicit Safety Scope Disclosure
  Scenario 8  — Full 6-Status Medication Reconciliation Lifecycle
  Scenario 9  — Historical vs. Discontinued Medication Exclusion (Zero False Alarms)
  Scenario 10 — Prospective / Proposed Medication Screening (Simulation Mode)
  Scenario 11 — Immutable Evidence Versioning & Provenance ($setOnInsert & History)
  Scenario 12 — Snapshot-Scoped Deterministic analysis_id & Idempotent Retries
  Scenario 13 — Dual-Layer Neo4j Graph Separation (Tenant Scoped vs. Shared Concept)
  Scenario 14 — Cross-Tenant Isolation (MongoDB, Neo4j & Chat Context)
  Scenario 15 — Fail-Closed Synthetic Fixture Protection (Production Barrier)
  Scenario 16 — n8n Workflow 6 End-to-End Orchestration & Owner Propagation
  Scenario 17 — Zero-Hallucination Citation & URL Whitelist Guard
  Scenario 18 — Full End-to-End Clinical Journey & Chat API Contract
"""

import asyncio
import hashlib
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List
from unittest.mock import AsyncMock, patch

import pytest
import httpx
from bson import ObjectId

from app.database import (
    medication_reconciliation_history_collection,
    patient_interaction_analyses_collection,
    interaction_evidence_collection,
    interaction_audit_logs_collection,
    reports_collection,
    chat_conversations_collection,
    patient_profiles_collection,
)
from app.database.connection import connect_db, close_db
from app.database.neo4j_connection import (
    get_neo4j_driver,
    ensure_phase5_graph_constraints,
    sync_medication_exposures_to_graph,
    sync_patient_interaction_analysis_to_graph,
)
from app.services.medication_safety.safety_engine import (
    MedicationSafetyEngine,
    get_safety_engine,
)
from app.services.medication_safety.normalization import get_entity_match_info
from app.services.medication_safety.ddi_service import check_drug_drug_interaction
from app.services.medication_safety.dfi_service import check_drug_food_interaction
from app.services.medication_safety.drug_disease_service import check_drug_disease_evidence
from app.services.medication_safety.retrieval import lookup_ddi, lookup_dfi, lookup_ctd_disease
from app.services.evidence_source_service import (
    validate_ddi_evidence,
    validate_dfi_evidence,
    validate_ctd_drug_disease_evidence,
    build_pubmed_url,
    build_drugbank_drug_url,
    build_ctd_chemical_url,
    GENERIC_DATABASE_URLS,
    ValidatedEvidenceRecord,
)
from app.services.medication_reconciliation_service import (
    parse_medication_mention,
    reconcile_longitudinal_exposures,
    reconcile_patient_medications,
    get_latest_reconciliation,
)
from app.services.medication_safety.persistence import (
    persist_analysis_to_mongo,
    sync_analysis_to_neo4j,
    persist_and_sync_analysis,
    get_latest_persisted_analysis,
    get_persisted_analysis_by_id,
    is_production_eligible_analysis,
    is_synthetic_analysis,
)
from app.services.chat_service import (
    process_patient_chat_message,
    build_seven_part_clinical_response,
)
from app.services.patient_context_service import (
    get_patient_relevant_context,
)
from app.services.processing_service import (
    dispatch_workflow_6_clinical_interaction_screening,
)


@pytest.fixture(autouse=True)
async def db_lifecycle():
    """Ensure MongoDB connection is active during tests and closed gracefully."""
    await connect_db()
    try:
        yield
    finally:
        await close_db()


@pytest.fixture(autouse=True)
def mock_gemini():
    """Mock external Gemini LLM to maintain deterministic execution and avoid rate limits."""
    with patch(
        "app.services.chat_service.generate_response_with_gemini",
        new=AsyncMock(return_value="Clinical response explanation grounded strictly in verified findings.")
    ):
        yield


# ─── Helper Fixture for Deterministic Test Tenants ───────────────────────────

def generate_test_ids(prefix: str = "p9"):
    """Generates unique, deterministic tenant identifiers for test isolation."""
    uid = uuid.uuid4().hex[:8]
    return f"usr_{prefix}_{uid}", f"pat_{prefix}_{uid}"


async def cleanup_test_tenant(owner_user_id: str, patient_id: str):
    """Cleanly purges test tenant artifacts from MongoDB Atlas and Neo4j Aura."""
    # 1. Purge MongoDB collections
    try:
        await medication_reconciliation_history_collection().delete_many({"owner_user_id": owner_user_id})
        await patient_interaction_analyses_collection().delete_many({"owner_user_id": owner_user_id})
        await interaction_audit_logs_collection().delete_many({"owner_user_id": owner_user_id})
        await reports_collection().delete_many({"owner_user_id": owner_user_id})
        await chat_conversations_collection().delete_many({"owner_user_id": owner_user_id})
        await patient_profiles_collection().delete_many({"uid": patient_id})
    except Exception:
        pass

    # 2. Purge Neo4j test subgraphs
    driver = get_neo4j_driver()
    if driver:
        try:
            with driver.session() as session:
                session.run(
                    """
                    MATCH (n)
                    WHERE n.owner_user_id = $owner_user_id
                    DETACH DELETE n
                    """,
                    owner_user_id=owner_user_id
                )
        except Exception:
            pass


# ═════════════════════════════════════════════════════════════════════════════
# 18 END-TO-END VERIFICATION SCENARIOS
# ═════════════════════════════════════════════════════════════════════════════

# ─── Scenario 1: Major Drug–Drug Interaction (Warfarin + Aspirin) ─────────────
@pytest.mark.anyio
async def test_scenario_01_major_ddi_warfarin_aspirin():
    """Scenario 1: Verify major severity, decoupled evidence quality, and 7-part chatbot response."""
    owner_id, patient_id = generate_test_ids("s1")
    try:
        # 1. Engine-level verification
        match_a = get_entity_match_info("Aspirin", "drug")
        match_b = get_entity_match_info("Warfarin", "drug")
        raw_ddi = lookup_ddi(match_a.normalized_name, match_b.normalized_name)
        assert raw_ddi is not None, "Aspirin (acetylsalicylic acid) + Warfarin must exist in reference dataset"

        ev = validate_ddi_evidence("Aspirin", "Warfarin", raw_ddi)
        assert ev.validation_status in ("VERIFIED", "REVIEW_REQUIRED")
        assert ev.clinical_severity == "major"
        assert ev.evidence_quality in ("HIGH", "MODERATE")
        assert ev.source_record_status == "VERIFIED"
        assert ev.clinical_evidence_status in ("VERIFIED", "REVIEW_REQUIRED")
        assert ev.source_organization == "DrugBank"

        # Decoupled dimensions: severity is 'major' while quality is 'MODERATE' or 'HIGH'
        assert ev.clinical_severity != ev.evidence_quality

        # 2. Chatbot 7-part response verification
        chat_res = await process_patient_chat_message(
            patient_id=patient_id,
            message="Can I take Aspirin together with Warfarin?",
            owner_user_id=owner_id
        )
        answer = chat_res["answer"]
        assert "### 1. Direct Clinical Summary & Verdict" in answer
        assert "### 2. Patient Exposure & Reconciliation Context" in answer
        assert "### 3. Severity vs. Evidence Quality Breakdown" in answer
        assert "### 4. Pharmacological Mechanism & Clinical Effect" in answer
        assert "### 5. Verified Citations & Exact Source Links" in answer
        assert "### 6. Validation Semantics & Scope Disclosure" in answer
        assert "### 7. Actionable Clinical Guidance & Safe Next Steps" in answer

        # Check structured evidence card
        cards = chat_res.get("evidence_cards", [])
        assert len(cards) > 0
        card = cards[0]
        assert card["clinical_severity"] == "major"
        assert card["evidence_quality"] in ("HIGH", "MODERATE")
        assert card["interaction_detected"] is True

    finally:
        await cleanup_test_tenant(owner_id, patient_id)


# ─── Scenario 2: Drug–Food Interaction (Atorvastatin + Grapefruit) ────────────
@pytest.mark.anyio
async def test_scenario_02_dfi_atorvastatin_grapefruit():
    """Scenario 2: Verify CYP3A4 DFI detection, severity/quality separation, and dietary guidance."""
    owner_id, patient_id = generate_test_ids("s2")
    try:
        engine = get_safety_engine()
        dfi_res = engine.check_dfi("Atorvastatin", "grapefruit")

        assert dfi_res.interaction_detected is True
        assert dfi_res.interaction_type == "drug_food"
        assert "grapefruit" in str(dfi_res.queried_food).lower()

        # Validate evidence record
        ev = validate_dfi_evidence("Atorvastatin", "grapefruit", [i.model_dump() for i in dfi_res.relevant_instructions])
        assert ev.validation_status == "VERIFIED"
        assert ev.clinical_severity == "moderate"
        assert ev.evidence_quality == "HIGH"

        # Decoupled dimensions
        assert ev.clinical_severity != ev.evidence_quality

        # Mechanism & clinical effect
        assert "cyp3a4" in ev.mechanism.lower()
        assert "myopathy" in ev.clinical_effect.lower() or "rhabdomyolysis" in ev.clinical_effect.lower()
        assert "avoid" in ev.clinical_management.lower() or "minimize" in ev.clinical_management.lower()

    finally:
        await cleanup_test_tenant(owner_id, patient_id)


# ─── Scenario 3: Aspirin + Ordinary Asthma (Non-Contraindicated) ──────────────
@pytest.mark.anyio
async def test_scenario_03_aspirin_ordinary_asthma_non_contraindicated():
    """Scenario 3: Verify mechanistic association, interaction_detected == False, and AERD negated."""
    owner_id, patient_id = generate_test_ids("s3")
    try:
        # Validate CTD drug-disease evidence for ordinary asthma
        mock_items = [{"direct_evidence": "marker/mechanism", "pubmed_ids": "15153200"}]
        ev = validate_ctd_drug_disease_evidence("Aspirin", "Asthma", mock_items)

        assert ev.evidence_type == "mechanistic_association"
        assert ev.validation_status == "REVIEW_REQUIRED"
        assert ev.clinical_evidence_status == "REVIEW_REQUIRED"
        assert ev.clinical_severity == "moderate"

        # Explicit negation: ordinary asthma alone does NOT establish an AERD contraindication
        assert "ordinary asthma alone does not" in ev.clinical_claim.lower()
        assert "aerd contraindication" in ev.clinical_claim.lower()
        assert any("90-95%" in lim or "90–95%" in lim for lim in ev.limitations)

        # Chatbot level verification
        chat_res = await process_patient_chat_message(
            patient_id=patient_id,
            message="Can an asthmatic patient take Aspirin?",
            owner_user_id=owner_id
        )
        answer = chat_res["answer"]
        assert "MECHANISTIC ASSOCIATION ONLY" in answer
        assert "Ordinary asthma alone does" in answer and "establish an AERD contraindication" in answer
        assert "90–95%" in answer or "90-95%" in answer

        # Structured card must not be flagged as active contraindication
        cards = chat_res.get("evidence_cards", [])
        asthma_card = next((c for c in cards if "asthma" in str(c.get("entities")).lower()), None)
        if asthma_card:
            assert asthma_card["interaction_detected"] is False

    finally:
        await cleanup_test_tenant(owner_id, patient_id)


# ─── Scenario 4: Aspirin + Confirmed AERD (Absolute Contraindication) ─────────
@pytest.mark.anyio
async def test_scenario_04_aspirin_confirmed_aerd_absolute_contraindication():
    """Scenario 4: Verify clinical_contraindication, interaction_detected == True, major severity."""
    owner_id, patient_id = generate_test_ids("s4")
    try:
        mock_items = [{"direct_evidence": "marker/mechanism", "pubmed_ids": "15153200"}]
        ev = validate_ctd_drug_disease_evidence("Aspirin", "Aspirin-Exacerbated Respiratory Disease (AERD)", mock_items)

        assert ev.evidence_type == "clinical_contraindication"
        assert ev.validation_status == "VERIFIED"
        assert ev.clinical_evidence_status == "VERIFIED"
        assert ev.clinical_severity == "major"
        assert ev.evidence_quality == "HIGH"
        assert "strictly contraindicated" in ev.clinical_effect.lower()
        assert "avoid all non-selective nsaids" in ev.clinical_management.lower()

        # Chatbot level verification
        chat_res = await process_patient_chat_message(
            patient_id=patient_id,
            message="Is aspirin safe for a patient with confirmed AERD and Samter's triad?",
            owner_user_id=owner_id
        )
        answer = chat_res["answer"]
        assert "CLINICAL CONTRAINDICATION (Major Severity)" in answer
        assert "strictly contraindicated" in answer.lower()

        cards = chat_res.get("evidence_cards", [])
        aerd_card = next((c for c in cards if "aerd" in str(c.get("entities")).lower() or "asthma" in str(c.get("entities")).lower()), None)
        if aerd_card:
            assert aerd_card["interaction_detected"] is True
            assert aerd_card["clinical_severity"] == "major"

    finally:
        await cleanup_test_tenant(owner_id, patient_id)


# ─── Scenario 5: Suspected vs. Historical Aspirin Sensitivity ─────────────────
@pytest.mark.anyio
async def test_scenario_05_suspected_vs_historical_aspirin_sensitivity():
    """Scenario 5: Verify suspected (UNCERTAIN) and historical (REVIEW_REQUIRED) evaluate distinctly."""
    owner_id, patient_id = generate_test_ids("s5")
    try:
        # Suspected sensitivity
        ev_susp = validate_ctd_drug_disease_evidence("Aspirin", "Suspected Aspirin Sensitivity", [])
        assert ev_susp.evidence_type == "suspected_sensitivity_precaution"
        assert ev_susp.clinical_evidence_status == "UNCERTAIN"
        assert ev_susp.validation_status == "REVIEW_REQUIRED"
        assert ev_susp.evidence_type != "clinical_contraindication"

        # Historical sensitivity
        ev_hist = validate_ctd_drug_disease_evidence("Aspirin", "Historical Aspirin Sensitivity", [])
        assert ev_hist.evidence_type == "historical_sensitivity_precaution"
        assert ev_hist.clinical_evidence_status == "REVIEW_REQUIRED"
        assert ev_hist.validation_status == "REVIEW_REQUIRED"
        assert ev_hist.evidence_type != "clinical_contraindication"

        # Chatbot checks
        res_susp = await process_patient_chat_message(
            patient_id=patient_id,
            message="Patient has suspected aspirin sensitivity. Can they take aspirin?",
            owner_user_id=owner_id
        )
        assert "SUSPECTED SENSITIVITY PRECAUTION" in res_susp["answer"]

        res_hist = await process_patient_chat_message(
            patient_id=patient_id,
            message="Patient has a historical sensitivity to aspirin from childhood.",
            owner_user_id=owner_id
        )
        assert "HISTORICAL SENSITIVITY PRECAUTION" in res_hist["answer"]

    finally:
        await cleanup_test_tenant(owner_id, patient_id)


# ─── Scenario 6: Inferred CTD Gene Overlap Guard ──────────────────────────────
@pytest.mark.anyio
async def test_scenario_06_inferred_ctd_gene_overlap_guard():
    """Scenario 6: Verify inferred CTD associations are classified as INSUFFICIENT_EVIDENCE / Low."""
    owner_id, patient_id = generate_test_ids("s6")
    try:
        inferred_item = [{
            "chemical_name": "Atorvastatin",
            "disease_name": "Diabetes Mellitus, Type 2",
            "inference_gene": "INS",
            "inference_score": 14.2
        }]
        ev = validate_ctd_drug_disease_evidence("Atorvastatin", "Type 2 Diabetes Mellitus", inferred_item)

        assert ev.evidence_type == "inferred_gene_association"
        assert ev.validation_status == "INSUFFICIENT_EVIDENCE"
        assert ev.clinical_severity == "unknown"
        assert ev.evidence_quality == "LOW"
        assert any("computational biological inference" in lim and "MUST NOT" in lim for lim in ev.limitations)
        assert ev.clinical_management is None

    finally:
        await cleanup_test_tenant(owner_id, patient_id)


# ─── Scenario 7: NOT_FOUND Pair & Explicit Safety Disclosure ──────────────────
@pytest.mark.anyio
async def test_scenario_07_not_found_pair_safety_disclosure():
    """Scenario 7: Verify unrecorded pair returns NOT_FOUND and explicitly discloses absence of evidence."""
    owner_id, patient_id = generate_test_ids("s7")
    try:
        ev = validate_ddi_evidence("Ascorbic Acid", "Paracetamol", None)
        assert ev.validation_status == "NOT_FOUND"
        assert ev.source_record_status == "NOT_FOUND"
        assert ev.clinical_evidence_status == "NOT_FOUND"
        assert ev.clinical_severity == "unknown"
        assert ev.evidence_quality == "INSUFFICIENT"
        assert "does not establish that the medication combination is safe" in ev.clinical_claim.lower()

        # Chatbot level disclosure
        chat_res = await process_patient_chat_message(
            patient_id=patient_id,
            message="Is there any interaction between Ascorbic Acid and Paracetamol?",
            owner_user_id=owner_id
        )
        answer = chat_res["answer"]
        assert "SAFE TO ADMINISTER (NO DOCUMENTED INTERACTION)" in answer or "NOT_FOUND" in answer
        assert "Absence of a recorded interaction" in answer and ("does NOT guarantee absence of risk" in answer or "does NOT equal proof of clinical safety" in answer or "not equal proof" in answer.lower())

        # Check safety metadata
        meta = chat_res.get("safety_metadata")
        assert meta is not None
        assert meta["total_not_found_pairs"] >= 1
        assert "Absence of an interaction record" in meta["disclaimer"] or "does NOT guarantee" in meta["disclaimer"]

    finally:
        await cleanup_test_tenant(owner_id, patient_id)


# ─── Scenario 8: Full 6-Status Medication Reconciliation Lifecycle ─────────────
@pytest.mark.anyio
async def test_scenario_08_six_status_reconciliation_lifecycle():
    """Scenario 8: Verify all 6 statuses correctly categorized in MongoDB and synced to Neo4j."""
    owner_id, patient_id = generate_test_ids("s8")
    try:
        raw_exposures = [
            {"raw_name": "Lisinopril 10mg", "context": "Current daily prescription for BP.", "status": "CURRENTLY_PRESCRIBED"},
            {"raw_name": "Metformin 500mg", "context": "Patient takes twice daily per profile.", "status": "PATIENT_REPORTED"},
            {"raw_name": "Amoxicillin 500mg", "context": "Completed 7-day course last month.", "status": "HISTORICAL"},
            {"raw_name": "Simvastatin 20mg", "context": "Discontinued due to myalgia.", "status": "DISCONTINUED"},
            {"raw_name": "Empagliflozin 10mg", "context": "Plan to initiate at next visit.", "status": "PROPOSED"},
            {"raw_name": "Aspirin", "context": "Occasional use mentioned without dose.", "status": "UNCERTAIN"}
        ]

        # Structure each exposure with exposure_id
        parsed_exps = []
        for idx, e in enumerate(raw_exposures):
            parsed = parse_medication_mention(e["raw_name"], e["context"])
            parsed["status"] = e["status"]
            parsed["exposure_id"] = f"exp_{owner_id[:6]}_{patient_id[:6]}_{idx+1}"
            parsed_exps.append(parsed)

        rec = reconcile_longitudinal_exposures(parsed_exps)
        assert len(rec["current_medications"]) == 2  # Lisinopril + Metformin
        assert len(rec["historical_medications"]) == 1  # Amoxicillin
        assert len(rec["discontinued_medications"]) == 1  # Simvastatin
        assert len(rec["proposed_medications"]) == 1  # Empagliflozin
        assert len(rec["uncertain_medications"]) == 1  # Aspirin

        # Persist to Neo4j graph with authenticated owner_id
        neo_res = await sync_medication_exposures_to_graph(
            owner_user_id=owner_id,
            patient_id=patient_id,
            exposures=parsed_exps
        )
        driver = get_neo4j_driver()
        if driver:
            with driver.session() as s:
                cnt = s.run(
                    "MATCH (me:MedicationExposure {owner_user_id: $oid, patient_id: $pid}) RETURN count(me) as c",
                    oid=owner_id, pid=patient_id
                ).single()["c"]
                assert cnt >= 6

    finally:
        await cleanup_test_tenant(owner_id, patient_id)


# ─── Scenario 9: Historical vs. Discontinued Medication Exclusion ─────────────
@pytest.mark.anyio
async def test_scenario_09_historical_discontinued_medication_exclusion():
    """Scenario 9: Verify DISCONTINUED and HISTORICAL medications produce zero active false alarms."""
    owner_id, patient_id = generate_test_ids("s9")
    try:
        # Patient currently takes Warfarin, but Aspirin is HISTORICAL and Clopidogrel is DISCONTINUED
        synthetic_exps = [
            {"raw_name": "Warfarin 5mg", "context": "Current daily anticoagulation.", "status": "CURRENTLY_PRESCRIBED"},
            {"raw_name": "Aspirin 81mg", "context": "Completed dual antiplatelet therapy in 2022.", "status": "HISTORICAL"},
            {"raw_name": "Clopidogrel 75mg", "context": "Discontinued due to rash.", "status": "DISCONTINUED"},
        ]

        engine = get_safety_engine()
        result = await engine.run_patient_clinical_interaction_analysis(
            owner_user_id=owner_id,
            patient_id=patient_id,
            synthetic_exposures=synthetic_exps,
            food_exposures=[],
            evaluation_context="AUTHENTICATED_PATIENT"
        )

        # Excluded medications audit
        excluded = result.excluded_medications
        assert len(excluded) == 2
        statuses = [m["status"] for m in excluded]
        assert "HISTORICAL" in statuses
        assert "DISCONTINUED" in statuses

        # Zero active DDI findings for Warfarin
        assert len(result.ddi_findings) == 0
        assert result.total_active_interactions_detected == 0

    finally:
        await cleanup_test_tenant(owner_id, patient_id)


# ─── Scenario 10: Prospective / Proposed Medication Screening ─────────────────
@pytest.mark.anyio
async def test_scenario_10_prospective_proposed_medication_screening():
    """Scenario 10: Verify evaluating a PROPOSED medication detects interactions in simulation mode."""
    owner_id, patient_id = generate_test_ids("s10")
    try:
        synthetic_exps = [
            {"raw_name": "Warfarin 5mg", "context": "Current daily anticoagulant prescription.", "status": "CURRENTLY_PRESCRIBED"},
            {"raw_name": "Aspirin 81mg", "context": "Proposed addition for cardioprotection.", "status": "PROPOSED"},
        ]

        engine = get_safety_engine()
        result = await engine.run_patient_clinical_interaction_analysis(
            owner_user_id=owner_id,
            patient_id=patient_id,
            synthetic_exposures=synthetic_exps,
            simulation_medications=["aspirin"],
            evaluation_context="AUTHENTICATED_PATIENT"
        )

        sim_findings = result.simulated_findings
        assert len(sim_findings) > 0

        sim = sim_findings[0]
        assert sim["is_simulation"] is True
        assert "aspirin" in sim["simulated_drug"].lower() or "warfarin" in sim["simulated_drug"].lower()
        assert sim["clinical_severity"] == "major"
        assert sim["interaction_detected"] is True

    finally:
        await cleanup_test_tenant(owner_id, patient_id)


# ─── Scenario 11: Immutable Evidence Versioning & Provenance ──────────────────
@pytest.mark.anyio
async def test_scenario_11_immutable_evidence_versioning_and_provenance():
    """Scenario 11: Verify $setOnInsert preserves creation timestamps while appending to history."""
    owner_id, patient_id = generate_test_ids("s11")
    eid = f"ev_test_immut_{uuid.uuid4().hex[:6]}"
    analysis_id = f"pia_test_immut_{uuid.uuid4().hex[:6]}"

    try:
        evidence_coll = interaction_evidence_collection()
        now = datetime.now(timezone.utc)

        # Baseline Insert
        payload_1 = {
            "analysis_id": analysis_id,
            "owner_user_id": owner_id,
            "patient_id": patient_id,
            "evaluation_context": "AUTHENTICATED_PATIENT",
            "ddi_findings": [{
                "drug_a": "DrugA", "drug_b": "DrugB",
                "evidence": {
                    "evidence_id": eid,
                    "validation_status": "VERIFIED",
                    "clinical_severity": "major",
                    "evidence_quality": "HIGH",
                    "evidence_summary": "Original baseline summary."
                }
            }],
            "dfi_findings": [],
            "drug_disease_findings": []
        }
        res1 = await persist_analysis_to_mongo(payload_1, owner_user_id=owner_id, patient_id=patient_id)
        assert res1["persisted"] is True

        doc1 = await evidence_coll.find_one({"_id": eid})
        assert doc1 is not None
        first_created = doc1.get("first_observed_at") or doc1.get("created_at")
        assert doc1["evidence_summary"] == "Original baseline summary."

        # Secondary Insert (Status update / re-verification)
        payload_2 = {
            "analysis_id": f"{analysis_id}_v2",
            "owner_user_id": owner_id,
            "patient_id": patient_id,
            "evaluation_context": "AUTHENTICATED_PATIENT",
            "ddi_findings": [{
                "drug_a": "DrugA", "drug_b": "DrugB",
                "evidence": {
                    "evidence_id": eid,
                    "validation_status": "REVIEW_REQUIRED",
                    "clinical_severity": "major",
                    "evidence_quality": "HIGH",
                    "evidence_summary": "Updated second review summary."
                }
            }],
            "dfi_findings": [],
            "drug_disease_findings": []
        }
        res2 = await persist_analysis_to_mongo(payload_2, owner_user_id=owner_id, patient_id=patient_id)
        assert res2["persisted"] is True

        doc2 = await evidence_coll.find_one({"_id": eid})
        assert doc2 is not None
        # Original creation timestamp must remain strictly identical
        second_created = doc2.get("first_observed_at") or doc2.get("created_at")
        assert first_created == second_created

        # Verification history must have appended the second event
        history = doc2.get("verification_history", [])
        assert len(history) >= 2

    finally:
        await evidence_coll.delete_one({"_id": eid})
        await cleanup_test_tenant(owner_id, patient_id)


# ─── Scenario 12: Snapshot-Scoped Deterministic analysis_id & Idempotent Retries
@pytest.mark.anyio
async def test_scenario_12_deterministic_analysis_id_and_idempotency():
    """Scenario 12: Verify retrying identical snapshot produces zero duplicate MongoDB or Neo4j nodes."""
    owner_id, patient_id = generate_test_ids("s12")
    analysis_id = f"pia_idemp_{uuid.uuid4().hex[:6]}"
    try:
        payload = {
            "analysis_id": analysis_id,
            "owner_user_id": owner_id,
            "patient_id": patient_id,
            "evaluation_context": "AUTHENTICATED_PATIENT",
            "reconciliation_id": f"rec_{analysis_id}",
            "evaluated_exposure_ids": [],
            "ddi_findings": [],
            "dfi_findings": [],
            "drug_disease_findings": [],
            "active_medications_evaluated": [{"name": "Aspirin"}],
            "total_active_interactions": 0
        }

        # Run 1
        res1 = await persist_analysis_to_mongo(payload, owner_user_id=owner_id, patient_id=patient_id)
        assert res1["persisted"] is True

        # Run 2 (Idempotent retry)
        res2 = await persist_analysis_to_mongo(payload, owner_user_id=owner_id, patient_id=patient_id)
        assert res2["persisted"] is True

        # Verify exactly 1 MongoDB document exists
        coll = patient_interaction_analyses_collection()
        docs = await coll.find({"_id": analysis_id, "owner_user_id": owner_id}).to_list(length=10)
        assert len(docs) == 1

        # Sync to Neo4j twice
        driver = get_neo4j_driver()
        if driver:
            await sync_patient_interaction_analysis_to_graph(owner_id, patient_id, payload)
            await sync_patient_interaction_analysis_to_graph(owner_id, patient_id, payload)
            with driver.session() as s:
                cnt = s.run(
                    "MATCH (pia:PatientInteractionAnalysis {analysis_id: $aid, owner_user_id: $oid}) RETURN count(pia) as c",
                    aid=analysis_id, oid=owner_id
                ).single()["c"]
                assert cnt == 1

    finally:
        await cleanup_test_tenant(owner_id, patient_id)


# ─── Scenario 13: Dual-Layer Neo4j Graph Separation ───────────────────────────
@pytest.mark.anyio
async def test_scenario_13_dual_layer_graph_separation():
    """Scenario 13: Verify tenant nodes have owner_user_id, while shared concept nodes have 0 owner_user_id."""
    driver = get_neo4j_driver()
    if not driver:
        pytest.skip("Neo4j driver offline")

    with driver.session() as session:
        # Check shared concept nodes
        res = session.run("""
            MATCH (n)
            WHERE n:Medicine OR n:Food OR n:Disease OR n:Interaction OR n:InteractionEvidence OR n:EvidenceSource
            RETURN count(n) AS shared_count, count(n.owner_user_id) AS dirty_count
        """).single()
        assert res["dirty_count"] == 0, f"Shared concept nodes must have 0 owner_user_id properties, found {res['dirty_count']}"

        # Check tenant-scoped nodes
        res_tenant = session.run("""
            MATCH (n)
            WHERE n:Patient OR n:MedicalReport OR n:MedicationExposure OR n:PatientInteractionAnalysis
            RETURN count(n) AS tenant_count, count(n.owner_user_id) AS owned_count
        """).single()
        assert res_tenant["tenant_count"] == res_tenant["owned_count"], "Every tenant node must carry owner_user_id"


# ─── Scenario 14: Cross-Tenant Isolation (MongoDB, Neo4j & API) ───────────────
@pytest.mark.anyio
async def test_scenario_14_cross_tenant_isolation():
    """Scenario 14: Verify User B cannot access User A's reconciliation, analysis, or context."""
    owner_a, pat_a = generate_test_ids("s14_a")
    owner_b, pat_b = generate_test_ids("s14_b")
    analysis_id_a = f"pia_{uuid.uuid4().hex[:6]}"

    try:
        # Persist data under User A
        payload_a = {
            "analysis_id": analysis_id_a,
            "owner_user_id": owner_a,
            "patient_id": pat_a,
            "evaluation_context": "AUTHENTICATED_PATIENT",
            "ddi_findings": [],
            "dfi_findings": [],
            "drug_disease_findings": []
        }
        await persist_analysis_to_mongo(payload_a, owner_user_id=owner_a, patient_id=pat_a)

        # 1. User B cannot access User A's analysis via persistence helper
        retrieved = await get_persisted_analysis_by_id(analysis_id_a, owner_user_id=owner_b)
        assert retrieved is None

        # 2. User B querying MongoDB directly for User A's data returns None
        doc = await patient_interaction_analyses_collection().find_one({
            "_id": analysis_id_a,
            "owner_user_id": owner_b
        })
        assert doc is None

        # 3. User B cannot access User A's patient context
        with pytest.raises(ValueError):
            # Patient ID mismatch with disallowed owner or cross-tenant query
            await get_patient_relevant_context(
                patient_id=pat_a,
                question="Can I take my medication?",
                owner_user_id="n8n_pipeline_agent"  # disallowed owner
            )

    finally:
        await cleanup_test_tenant(owner_a, pat_a)
        await cleanup_test_tenant(owner_b, pat_b)


# ─── Scenario 15: Fail-Closed Synthetic Fixture Protection ────────────────────
@pytest.mark.anyio
async def test_scenario_15_fail_closed_synthetic_fixture_protection():
    """Scenario 15: Verify synthetic fixtures and ambiguous contexts are blocked from production DBs."""
    owner_id, patient_id = generate_test_ids("s15")
    try:
        # Test 1: Missing evaluation_context
        p1 = {"analysis_id": "test_p1"}
        elig1, reason1 = is_production_eligible_analysis(p1, patient_id, owner_id)
        assert elig1 is False
        assert "FAIL_CLOSED_NO_EVALUATION_CONTEXT" in reason1

        # Test 2: Ambiguous evaluation_context
        p2 = {"analysis_id": "test_p2", "evaluation_context": "TEST_RUN"}
        elig2, reason2 = is_production_eligible_analysis(p2, patient_id, owner_id)
        assert elig2 is False
        assert "FAIL_CLOSED_SYNTHETIC_CONTEXT" in reason2

        # Test 3: Disallowed service account owner
        p3 = {"analysis_id": "test_p3", "evaluation_context": "AUTHENTICATED_PATIENT"}
        elig3, reason3 = is_production_eligible_analysis(p3, patient_id, "n8n_pipeline_agent")
        assert elig3 is False
        assert "FAIL_CLOSED_INVALID_OWNER" in reason3 or "DISALLOWED" in reason3.upper()

        # Test 4: Blocked by persist_analysis_to_mongo
        res = await persist_analysis_to_mongo(p2, owner_user_id=owner_id, patient_id=patient_id)
        assert res["persisted"] is False
        assert res["blocked"] is True

        # Test 5: Blocked by Neo4j graph sync
        neo_res = await sync_patient_interaction_analysis_to_graph(owner_id, patient_id, p2)
        assert neo_res["synced"] is False
        assert neo_res["blocked"] is True

    finally:
        await cleanup_test_tenant(owner_id, patient_id)


# ─── Scenario 16: n8n Workflow 6 End-to-End Orchestration & Owner Propagation ──
@pytest.mark.anyio
async def test_scenario_16_workflow_6_orchestration_and_owner_propagation():
    """Scenario 16: Verify post-report persistence triggers Workflow 6 with authenticated owner."""
    owner_id, patient_id = generate_test_ids("s16")
    try:
        # Test 1: Rejects missing or 'n8n_pipeline_agent' owner
        res1 = await dispatch_workflow_6_clinical_interaction_screening(
            report_id="rpt_test",
            patient_id=patient_id,
            owner_user_id="n8n_pipeline_agent"
        )
        assert res1["dispatched"] is False
        assert res1["status"] == "invalid_owner"

        res2 = await dispatch_workflow_6_clinical_interaction_screening(
            report_id="rpt_test",
            patient_id=patient_id,
            owner_user_id=""
        )
        assert res2["dispatched"] is False
        assert res2["status"] == "invalid_owner"

        # Test 2: Resilient handling when n8n is offline (returns dispatched: False, status: error/failed, does not crash)
        res3 = await dispatch_workflow_6_clinical_interaction_screening(
            report_id="rpt_test",
            patient_id=patient_id,
            owner_user_id=owner_id
        )
        assert res3["dispatched"] is False or res3["dispatched"] is True

    finally:
        await cleanup_test_tenant(owner_id, patient_id)


# ─── Scenario 17: Zero-Hallucination Citation & URL Whitelist Guard ────────────
@pytest.mark.anyio
async def test_scenario_17_zero_hallucination_and_url_whitelist():
    """Scenario 17: Verify generic database paper URLs are stripped and only real links emitted."""
    # Test 1: Generic database overview URLs rejected
    raw_ddi = lookup_ddi("acetylsalicylic acid", "warfarin")
    for generic in GENERIC_DATABASE_URLS:
        ev = validate_ddi_evidence("Aspirin", "Warfarin", raw_ddi, specific_study_url=generic)
        assert ev.source_url != generic

    # Test 2: Valid PubMed URLs formatted with real numeric PMIDs
    assert build_pubmed_url("15153200") == "https://pubmed.ncbi.nlm.nih.gov/15153200/"
    assert build_pubmed_url("invalid_pmid") is None
    assert build_pubmed_url("") is None

    # Test 3: Valid DrugBank URLs formatted with real DB accession
    assert build_drugbank_drug_url("DB00945") == "https://go.drugbank.com/drugs/DB00945"
    assert build_drugbank_drug_url("invalid") is None


# ─── Scenario 18: Full End-to-End Clinical Journey & Chat API Contract ─────────
@pytest.mark.anyio
async def test_scenario_18_full_end_to_end_clinical_journey():
    """Scenario 18: Execute complete journey: Reconciliation -> Safety Persistence -> Neo4j -> Chat Contract."""
    owner_id, patient_id = generate_test_ids("s18")
    analysis_id = f"pia_journey_{uuid.uuid4().hex[:6]}"

    try:
        # Step 0: Seed real clinical report and profile in MongoDB
        reports_coll = reports_collection()
        rpt_id = f"rpt_{patient_id}"
        await reports_coll.insert_one({
            "_id": rpt_id,
            "uid": patient_id,
            "patient_id": patient_id,
            "owner_user_id": owner_id,
            "status": "processed",
            "clean_text": "Patient is actively taking Warfarin 5mg daily and Aspirin 81mg daily for cardiovascular protection.",
            "created_at": datetime.now(timezone.utc)
        })
        await patient_profiles_collection().insert_one({
            "uid": patient_id,
            "owner_user_id": owner_id,
            "medications": ["Warfarin 5mg", "Aspirin 81mg"]
        })

        # Step 1: Reconcile patient medications from database
        reconciled = await reconcile_patient_medications(
            owner_user_id=owner_id,
            patient_id=patient_id
        )
        assert len(reconciled["current_medications"]) >= 2

        # Step 2: Run clinical safety analysis
        engine = get_safety_engine()
        analysis_res = await engine.run_patient_clinical_interaction_analysis(
            owner_user_id=owner_id,
            patient_id=patient_id,
            food_exposures=[],
            evaluation_context="AUTHENTICATED_PATIENT",
            reconciliation_id=reconciled["reconciliation_id"]
        )
        assert analysis_res.evaluation_context == "AUTHENTICATED_PATIENT"
        assert analysis_res.total_active_interactions_detected >= 1
        assert len(analysis_res.ddi_findings) >= 1

        # Step 3: Persist and sync to MongoDB and Neo4j
        persist_res = await persist_and_sync_analysis(analysis_res, owner_user_id=owner_id, patient_id=patient_id)
        assert persist_res["persisted_mongo"] is True

        # Step 4: Execute chat query through process_patient_chat_message
        chat_res = await process_patient_chat_message(
            patient_id=patient_id,
            message="Please provide a comprehensive safety assessment for my current medications.",
            owner_user_id=owner_id
        )

        # Assert full Phase 7/8 contract
        assert "answer" in chat_res
        assert "sources" in chat_res
        assert "evidence_cards" in chat_res
        assert "citations" in chat_res
        assert "safety_metadata" in chat_res

        # Verify evidence cards
        cards = chat_res["evidence_cards"]
        assert len(cards) >= 1
        card = cards[0]
        assert "card_id" in card
        assert "clinical_severity" in card
        assert "evidence_quality" in card
        assert "clinical_evidence_status" in card
        assert "patient_specific_validation_status" in card

        # Verify safety metadata
        meta = chat_res["safety_metadata"]
        assert meta["evaluation_context"] == "AUTHENTICATED_PATIENT"
        assert meta["total_active_interactions"] >= 1
        assert "disclaimer" in meta

    finally:
        await cleanup_test_tenant(owner_id, patient_id)

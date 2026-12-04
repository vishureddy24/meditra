"""
Phase 7 Verification Suite: Chatbot Evidence-First RAG Integration.

Tests:
  1. Tenant-Scoped Context Assembly & Disallowed Owner Rejection
  2. Longitudinal Medication Reconciliation History Retrieval across all 6 statuses
  3. Mandatory 7-Part Clinical Response Structure & Formatting
  4. Aspirin + Ordinary Asthma vs. Confirmed AERD vs. Suspected/Historical Sensitivity (4-tier distinction)
  5. Zero-Hallucination & Citation Whitelist Integrity (Real PMIDs/URLs only)
  6. Explicit NOT_FOUND Disclosure Enforcement
  7. Discontinued & Historical Medication Status Distinctions (No false alarms)
  8. Prospective In-Memory Queries Fail-Closed Against Persistence Pollution
  9. Strict Cross-Tenant Isolation in Patient Context and Chatbot Memory
  10. FastAPI /api/v1/chat Endpoint Schema & Phase 8 Structured Payload Delivery
"""

import pytest
import uuid
import re
from datetime import datetime, timezone
from unittest.mock import patch, AsyncMock
from fastapi.testclient import TestClient

from app.main import app
from app.api.auth.middleware import get_current_user
from app.services.patient_context_service import (
    get_patient_relevant_context,
    classify_question_intent
)
from app.services.chat_service import (
    process_patient_chat_message,
    build_seven_part_clinical_response,
    _get_clinical_system_instruction
)
from app.database import (
    medication_reconciliation_history_collection,
    patient_interaction_analyses_collection,
    chat_conversations_collection
)
from app.database.connection import connect_db, close_db
from app.services.evidence_source_service import GENERIC_DATABASE_URLS


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
async def init_database():
    """Initialise MongoDB connection for test execution."""
    await connect_db()
    yield
    await close_db()


@pytest.fixture(autouse=True)
def mock_gemini_calls():
    """Mock remote Gemini API call to guarantee deterministic, rate-limit-free test execution."""
    with patch(
        "app.services.chat_service.generate_response_with_gemini",
        new=AsyncMock(return_value="Clinical response explanation grounded strictly in verified findings.")
    ):
        yield


# ─── 1. Tenant-Scoped Context Assembly & Owner Rejection ────────────────────

@pytest.mark.anyio
async def test_context_assembly_rejects_disallowed_owners():
    """Verify that placeholder/agent owners are strictly rejected with ValueError."""
    for disallowed in ["n8n_pipeline_agent", "mock_owner", "test_owner", "unknown", "system", "anonymous", ""]:
        with pytest.raises(ValueError) as excinfo:
            await get_patient_relevant_context(
                patient_id="patient_valid_123",
                question="Can I take aspirin with warfarin?",
                owner_user_id=disallowed
            )
        assert "Invalid or disallowed owner_user_id" in str(excinfo.value)


@pytest.mark.anyio
async def test_context_assembly_retrieves_all_six_medication_statuses():
    """Verify context assembly retrieves all 6 longitudinal reconciliation statuses."""
    owner_id = f"owner_recon_{uuid.uuid4().hex[:6]}"
    patient_id = f"pat_recon_{uuid.uuid4().hex[:6]}"
    now = datetime.now(timezone.utc)

    # Insert a synthetic reconciliation document in MongoDB
    mock_recon_doc = {
        "reconciliation_id": f"rec_{uuid.uuid4().hex[:8]}",
        "owner_user_id": owner_id,
        "patient_id": patient_id,
        "reconciled_at": now,
        "current_medications": [
            {"standardized_name": "atorvastatin", "raw_name": "Lipitor 20mg", "medication_status": "CURRENTLY_PRESCRIBED", "dose_and_frequency": "20mg daily"},
            {"standardized_name": "aspirin", "raw_name": "Baby Aspirin", "medication_status": "PATIENT_REPORTED", "dose_and_frequency": "81mg daily"}
        ],
        "historical_medications": [
            {"standardized_name": "metformin", "raw_name": "Metformin 500mg", "medication_status": "HISTORICAL"}
        ],
        "discontinued_medications": [
            {"standardized_name": "lisinopril", "raw_name": "Lisinopril 10mg", "medication_status": "DISCONTINUED"}
        ],
        "proposed_medications": [
            {"standardized_name": "amlodipine", "raw_name": "Amlodipine 5mg", "medication_status": "PROPOSED"}
        ],
        "uncertain_medications": [
            {"standardized_name": "omeprazole", "raw_name": "Acid Reducer", "medication_status": "UNCERTAIN"}
        ],
        "total_exposures_evaluated": 6,
        "total_unique_concepts": 6
    }
    await medication_reconciliation_history_collection().insert_one(mock_recon_doc)

    ctx = await get_patient_relevant_context(
        patient_id=patient_id,
        question="What medicines am I currently taking?",
        owner_user_id=owner_id
    )

    recon_data = ctx.get("reconciliation", {})
    assert len(recon_data.get("current", [])) == 2
    assert len(recon_data.get("historical", [])) == 1
    assert len(recon_data.get("discontinued", [])) == 1
    assert len(recon_data.get("proposed", [])) == 1
    assert len(recon_data.get("uncertain", [])) == 1

    # Verify active medicines are populated
    med_names = [m.get("name").lower() for m in ctx.get("medicines", []) if isinstance(m, dict)]
    assert "atorvastatin" in med_names
    assert "aspirin" in med_names


# ─── 2. Mandatory 7-Part Format & Grounding ─────────────────────────────────

@pytest.mark.anyio
async def test_seven_part_clinical_response_structure_ddi():
    """Verify DDI queries produce all 7 required clinical sections and structured cards."""
    owner_id = f"owner_ddi_{uuid.uuid4().hex[:6]}"
    patient_id = f"pat_ddi_{uuid.uuid4().hex[:6]}"

    res = await process_patient_chat_message(
        patient_id=patient_id,
        message="Can I take aspirin with warfarin?",
        owner_user_id=owner_id
    )

    answer = res["answer"]
    # Verify all 7 section headings are present
    assert "### 1. Direct Clinical Summary & Verdict" in answer
    assert "### 2. Patient Exposure & Reconciliation Context" in answer
    assert "### 3. Severity vs. Evidence Quality Breakdown" in answer
    assert "### 4. Pharmacological Mechanism & Clinical Effect" in answer
    assert "### 5. Verified Citations & Exact Source Links" in answer
    assert "### 6. Validation Semantics & Scope Disclosure" in answer
    assert "### 7. Actionable Clinical Guidance & Safe Next Steps" in answer

    # Verify verdict details
    assert "CLINICAL INTERACTION DETECTED" in answer
    assert "bleeding" in answer.lower()

    # Verify structured metadata
    assert len(res["evidence_cards"]) >= 1
    card = res["evidence_cards"][0]
    assert card["interaction_type"] == "drug_drug"
    assert card["clinical_severity"] == "major"
    assert card["evidence_quality"] == "MODERATE"
    assert card["clinical_evidence_status"] == "REVIEW_REQUIRED"

    assert len(res["citations"]) >= 1
    assert res["safety_metadata"] is not None
    assert res["safety_metadata"]["contains_contraindication"] is True


# ─── 3. Aspirin + Asthma vs. AERD 4-Tier Distinction ────────────────────────

@pytest.mark.anyio
async def test_aspirin_ordinary_asthma_not_contraindicated():
    """Ordinary asthma alone MUST NOT trigger a confirmed AERD contraindication."""
    owner_id = f"owner_asthma_{uuid.uuid4().hex[:6]}"
    patient_id = f"pat_asthma_{uuid.uuid4().hex[:6]}"

    res = await process_patient_chat_message(
        patient_id=patient_id,
        message="Can I take aspirin with ordinary asthma?",
        owner_user_id=owner_id
    )
    answer = res["answer"]

    # Verify Section 1 reflects mechanistic association only
    assert "MECHANISTIC ASSOCIATION ONLY" in answer
    assert "Ordinary asthma alone does" in answer and "establish an AERD contraindication" in answer
    assert "90–95%" in answer or "90-95%" in answer

    # Verify no active contraindication
    card = next((c for c in res["evidence_cards"] if "asthma" in str(c["entities"]).lower()), None)
    if card:
        assert card["interaction_detected"] is False
        assert card["clinical_evidence_status"] == "REVIEW_REQUIRED"


@pytest.mark.anyio
async def test_aspirin_confirmed_aerd_is_contraindicated():
    """Confirmed AERD / Samter's Triad MUST produce a confirmed major contraindication."""
    owner_id = f"owner_aerd_{uuid.uuid4().hex[:6]}"
    patient_id = f"pat_aerd_{uuid.uuid4().hex[:6]}"

    res = await process_patient_chat_message(
        patient_id=patient_id,
        message="Is aspirin safe for a patient with confirmed AERD and Samter's triad?",
        owner_user_id=owner_id
    )
    answer = res["answer"]

    # Verify Section 1 reflects clinical contraindication
    assert "CLINICAL CONTRAINDICATION (Major Severity)" in answer
    assert "strictly contraindicated" in answer.lower()

    card = next((c for c in res["evidence_cards"] if "aerd" in str(c["entities"]).lower() or "asthma" in str(c["entities"]).lower()), None)
    if card:
        assert card["interaction_detected"] is True
        assert card["clinical_severity"] == "major"


@pytest.mark.anyio
async def test_aspirin_suspected_and_historical_sensitivity_precaution():
    """Suspected and historical sensitivities trigger precautions without AERD alarms."""
    owner_id = f"owner_prec_{uuid.uuid4().hex[:6]}"
    patient_id = f"pat_prec_{uuid.uuid4().hex[:6]}"

    # Suspected sensitivity
    res_susp = await process_patient_chat_message(
        patient_id=patient_id,
        message="Patient has suspected aspirin sensitivity. Can they take aspirin?",
        owner_user_id=owner_id
    )
    assert "SUSPECTED SENSITIVITY PRECAUTION" in res_susp["answer"]

    # Historical sensitivity
    res_hist = await process_patient_chat_message(
        patient_id=patient_id,
        message="Patient has a historical sensitivity to aspirin from childhood.",
        owner_user_id=owner_id
    )
    assert "HISTORICAL SENSITIVITY PRECAUTION" in res_hist["answer"]


# ─── 4. Zero-Hallucination & Citation Integrity ─────────────────────────────

@pytest.mark.anyio
async def test_zero_hallucination_and_citation_integrity():
    """Verify all citations use authenticated sources and no generic NAR papers."""
    owner_id = f"owner_cite_{uuid.uuid4().hex[:6]}"
    patient_id = f"pat_cite_{uuid.uuid4().hex[:6]}"

    res = await process_patient_chat_message(
        patient_id=patient_id,
        message="Check drug interaction between aspirin and warfarin.",
        owner_user_id=owner_id
    )

    for cite in res["citations"]:
        url = cite.get("source_url")
        if url:
            # Must not be any generic database overview paper
            assert url not in GENERIC_DATABASE_URLS
            assert "academic.oup.com/nar/article" not in url
            # Must be from an authentic biomedical authority
            assert any(domain in url for domain in ["pubmed.ncbi.nlm.nih.gov", "drugbank.com", "dailymed.nlm.nih.gov", "ctdbase.org"])

        pmid = cite.get("pmid")
        if pmid:
            # Must be strictly numeric
            assert pmid.isdigit()
            assert len(pmid) >= 6


# ─── 5. NOT_FOUND Disclosure Enforcement ────────────────────────────────────

@pytest.mark.anyio
async def test_not_found_disclosure_enforced():
    """Verify that unrecorded interactions include the mandatory safety disclaimer."""
    owner_id = f"owner_nf_{uuid.uuid4().hex[:6]}"
    patient_id = f"pat_nf_{uuid.uuid4().hex[:6]}"

    res = await process_patient_chat_message(
        patient_id=patient_id,
        message="Can I take ascorbic acid with paracetamol?",
        owner_user_id=owner_id
    )
    answer = res["answer"]

    assert "### 1. Direct Clinical Summary & Verdict" in answer
    assert "NO DOCUMENTED INTERACTION FOUND" in answer
    assert "Absence of a recorded interaction in curated reference databases does NOT equal proof of clinical safety" in answer or "does not equal proof of clinical safety" in answer.lower()


# ─── 6. Discontinued & Historical Medication Context ────────────────────────

@pytest.mark.anyio
async def test_discontinued_and_historical_medication_context():
    """Discontinued medications must be distinguished and not trigger false current alarms."""
    owner_id = f"owner_disc_{uuid.uuid4().hex[:6]}"
    patient_id = f"pat_disc_{uuid.uuid4().hex[:6]}"

    mock_recon_doc = {
        "reconciliation_id": f"rec_{uuid.uuid4().hex[:8]}",
        "owner_user_id": owner_id,
        "patient_id": patient_id,
        "reconciled_at": datetime.now(timezone.utc),
        "current_medications": [
            {"standardized_name": "warfarin", "raw_name": "Coumadin 5mg", "medication_status": "CURRENTLY_PRESCRIBED"}
        ],
        "historical_medications": [],
        "discontinued_medications": [
            {"standardized_name": "aspirin", "raw_name": "Aspirin 81mg", "medication_status": "DISCONTINUED"}
        ],
        "proposed_medications": [],
        "uncertain_medications": [],
        "total_exposures_evaluated": 2,
        "total_unique_concepts": 2
    }
    await medication_reconciliation_history_collection().insert_one(mock_recon_doc)

    res = await process_patient_chat_message(
        patient_id=patient_id,
        message="Are my active medications safe?",
        owner_user_id=owner_id
    )
    answer = res["answer"]

    # Verify Section 2 shows aspirin as discontinued
    assert "Discontinued Medications:" in answer
    assert "aspirin" in answer.lower()
    assert "Excluded from active alarms" in answer or "Explicitly ceased" in answer


# ─── 7. Prospective Queries Do Not Pollute Persistence ──────────────────────

@pytest.mark.anyio
async def test_prospective_queries_do_not_pollute_persistence():
    """Ad-hoc queries in chat must evaluate in-memory without polluting MongoDB."""
    owner_id = f"owner_poll_{uuid.uuid4().hex[:6]}"
    patient_id = f"pat_poll_{uuid.uuid4().hex[:6]}"

    initial_count = await patient_interaction_analyses_collection().count_documents({
        "owner_user_id": owner_id,
        "patient_id": patient_id
    })

    # Run prospective ad-hoc query
    await process_patient_chat_message(
        patient_id=patient_id,
        message="What happens if I combine simvastatin with amiodarone?",
        owner_user_id=owner_id
    )

    final_count = await patient_interaction_analyses_collection().count_documents({
        "owner_user_id": owner_id,
        "patient_id": patient_id
    })
    assert final_count == initial_count, "Prospective chat query must NOT create documents in patient_interaction_analyses."


# ─── 8. Strict Cross-Tenant Isolation ───────────────────────────────────────

@pytest.mark.anyio
async def test_cross_tenant_isolation_chat_and_context():
    """Tenant B must never access Tenant A's patient reconciliation or analyses."""
    tenant_a = f"tenant_a_{uuid.uuid4().hex[:6]}"
    tenant_b = f"tenant_b_{uuid.uuid4().hex[:6]}"
    patient_shared_id = f"patient_{uuid.uuid4().hex[:6]}"

    # Tenant A creates reconciliation
    await medication_reconciliation_history_collection().insert_one({
        "reconciliation_id": f"rec_{uuid.uuid4().hex[:8]}",
        "owner_user_id": tenant_a,
        "patient_id": patient_shared_id,
        "reconciled_at": datetime.now(timezone.utc),
        "current_medications": [{"standardized_name": "tacrolimus", "raw_name": "Prograf"}],
        "historical_medications": [],
        "discontinued_medications": [],
        "proposed_medications": [],
        "uncertain_medications": [],
        "total_exposures_evaluated": 1,
        "total_unique_concepts": 1
    })

    # Tenant B queries context for the same patient_id
    ctx_b = await get_patient_relevant_context(
        patient_id=patient_shared_id,
        question="What medicines am I taking?",
        owner_user_id=tenant_b
    )

    recon_b = ctx_b.get("reconciliation", {})
    # Tenant B must NOT see tacrolimus
    current_names_b = [m.get("standardized_name") for m in recon_b.get("current", [])]
    assert "tacrolimus" not in current_names_b


# ─── 9. FastAPI /api/v1/chat Endpoint Contract & Payload ────────────────────

@pytest.mark.anyio
async def test_api_chat_endpoint_contract_and_payload():
    """Verify FastAPI /api/v1/chat returns structured evidence_cards and citations."""
    mock_uid = f"user_{uuid.uuid4().hex[:8]}"

    def mock_get_current_user():
        return {"uid": mock_uid, "email": "test_user@meditra.ai"}

    app.dependency_overrides[get_current_user] = mock_get_current_user
    try:
        with TestClient(app) as local_client:
            response = local_client.post(
                "/api/v1/chat",
                json={"message": "Can I take aspirin with warfarin?"}
            )
            assert response.status_code == 200
            data = response.json()

            assert "answer" in data
            assert "evidence_cards" in data
            assert "citations" in data
            assert "safety_metadata" in data
            assert isinstance(data["evidence_cards"], list)
            assert len(data["evidence_cards"]) >= 1
            assert "### 1. Direct Clinical Summary & Verdict" in data["answer"]
    finally:
        app.dependency_overrides.pop(get_current_user, None)


@pytest.mark.anyio
async def test_api_chat_endpoint_rejects_disallowed_owner():
    """Verify endpoint rejects placeholder/agent identities with HTTP 400."""
    def mock_agent_user():
        return {"uid": "n8n_pipeline_agent", "email": "agent@meditra.ai"}

    app.dependency_overrides[get_current_user] = mock_agent_user
    try:
        with TestClient(app) as local_client:
            response = local_client.post(
                "/api/v1/chat",
                json={"message": "What are my interactions?"}
            )
            assert response.status_code == 400
            assert "Disallowed or placeholder" in response.json()["detail"]
    finally:
        app.dependency_overrides.pop(get_current_user, None)

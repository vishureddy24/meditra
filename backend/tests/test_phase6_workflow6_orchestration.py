"""
Phase 6 Test Suite: n8n Workflow 6 Deployment & Background Clinical Interaction Screening Orchestration.

Tests:
  1. Workflow JSON Structural & Security Audit Tests:
     - workflow_6_clinical_interaction_analysis.json node topology, webhook path, parameter validation.
     - Upstream workflows (Workflow 3, Workflow 4, Workflow 5) parameter mapping and owner propagation.
     - Zero occurrences of hardcoded 'n8n_pipeline_agent' as an owner fallback.
  2. Service & Webhook Orchestration Tests:
     - processing_service.py dispatch payload and header construction.
     - Adversarial rejection when owner_user_id is missing, placeholder, or 'n8n_pipeline_agent'.
     - Graceful handling when n8n webhook is unreachable, times out, or returns HTTP error.
  3. FastAPI Clinical Analysis Endpoint Security:
     - Rejection of 'n8n_pipeline_agent' and empty owner_user_id (400 Bad Request).
     - Cross-tenant report ownership enforcement (403 Forbidden).
     - Fail-closed synthetic context enforcement (blocks production persistence).
  4. End-to-End Orchestration Simulation:
     - Sequenced post-persistence reconciliation -> Workflow 6 contract -> idempotent analysis & persistence.
"""

import asyncio
import json
from pathlib import Path
from typing import Any, Dict

_N8N_DIR = Path(__file__).resolve().parents[2] / "n8n"
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from bson import ObjectId

from app.api.routes.pipeline_routes import PersistReportRequest
from app.main import app
from app.config import get_settings
from app.database import (
    reports_collection,
    patient_interaction_analyses_collection,
    interaction_evidence_collection,
    interaction_audit_logs_collection,
)
from app.database.connection import connect_db, close_db
from app.database.neo4j_connection import get_neo4j_driver
from app.services.processing_service import dispatch_workflow_6_clinical_interaction_screening


def run_async(coro_or_fn, *args, **kwargs):
    """Executes an async function or coroutine with active MongoDB connection and cleanup."""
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


# ═══════════════════════════════════════════════════════════════════════════════
# 1. Workflow JSON Structural & Security Audit Tests
# ═══════════════════════════════════════════════════════════════════════════════

def test_workflow_6_json_validity_and_node_topology():
    """Verify that Workflow 6 JSON exists, is valid JSON, and has all expected nodes and connections."""
    wf_path = _N8N_DIR / "workflow_6_clinical_interaction_analysis.json"
    assert wf_path.exists(), "Workflow 6 JSON file must exist"

    with open(wf_path, "r", encoding="utf-8") as f:
        wf = json.load(f)

    assert wf.get("name") == "Clinical Interaction Analysis Agent"
    assert "nodes" in wf
    assert "connections" in wf

    node_names = [n["name"] for n in wf["nodes"]]
    expected_nodes = [
        "Workflow 6 Webhook",
        "When Executed by Another Workflow",
        "Validate Analysis Input",
        "IF - Input Valid",
        "Execute Clinical Analysis API",
        "IF - Analysis Succeeded",
        "Format Analysis Summary",
        "Respond Success",
        "Build Validation Error Response",
        "Build API Error Response",
        "Respond Error",
    ]
    for expected in expected_nodes:
        assert expected in node_names, f"Node '{expected}' missing from Workflow 6"

    # Check Webhook configuration
    webhook_node = next(n for n in wf["nodes"] if n["name"] == "Workflow 6 Webhook")
    assert webhook_node["type"] == "n8n-nodes-base.webhook"
    assert webhook_node["parameters"]["path"] == "workflow-6-clinical-interaction-analysis"
    assert webhook_node["parameters"]["httpMethod"] == "POST"

    # Check Validate Analysis Input node
    val_node = next(n for n in wf["nodes"] if n["name"] == "Validate Analysis Input")
    js_code = val_node["parameters"]["jsCode"]
    assert "owner_user_id" in js_code
    assert "n8n_pipeline_agent" in js_code
    assert "reconciliation_id" in js_code
    assert "AUTHENTICATED_PATIENT" in js_code

    # Check HTTP Request node configuration
    http_node = next(n for n in wf["nodes"] if n["name"] == "Execute Clinical Analysis API")
    assert http_node["type"] == "n8n-nodes-base.httpRequest"
    assert "/api/v1/medication-safety/analysis" in http_node["parameters"]["url"]
    headers = [p["name"] for p in http_node["parameters"]["headerParameters"]["parameters"]]
    assert "X-Owner-User-Id" in headers
    assert "X-Patient-Id" in headers
    assert "X-Evaluation-Context" in headers


def test_upstream_workflow_4_audit_and_owner_propagation():
    """Verify that Workflow 4 defines owner_user_id and eliminates 'n8n_pipeline_agent' fallback."""
    wf_path = _N8N_DIR / "workflow_4_patient_knowledge_graph.json"
    assert wf_path.exists()

    with open(wf_path, "r", encoding="utf-8") as f:
        wf = json.load(f)

    # 1. Trigger inputs must declare owner_user_id
    trigger_node = next(n for n in wf["nodes"] if n["name"] == "When Executed by Another Workflow")
    val_names = [v["name"] for v in trigger_node["parameters"]["workflowInputs"]["values"]]
    assert "owner_user_id" in val_names, "Workflow 4 trigger inputs must include 'owner_user_id'"

    # 2. Validate Graph Input must block n8n_pipeline_agent
    val_node = next(n for n in wf["nodes"] if n["name"] == "Validate Graph Input")
    js_code = val_node["parameters"]["jsCode"]
    assert "n8n_pipeline_agent" in js_code, "Workflow 4 validation must explicitly check for n8n_pipeline_agent"

    # 3. Call Graph API must pass owner_user_id directly
    api_node = next(n for n in wf["nodes"] if n["name"] == "Call Graph API")
    jb = api_node["parameters"]["jsonBody"]
    assert '"owner_user_id": "{{ $json.owner_user_id }}"' in jb, "Call Graph API must forward owner_user_id without n8n_pipeline_agent fallback"

    # 4. Execute Workflow 5 must forward owner_user_id
    wf5_node = next(n for n in wf["nodes"] if n["name"] == "Execute Workflow 5")
    inputs = wf5_node["parameters"]["workflowInputs"]["value"]
    assert "owner_user_id" in inputs, "Workflow 4 must pass owner_user_id to Workflow 5"


def test_upstream_workflow_5_audit_and_owner_propagation():
    """Verify that Workflow 5 defines owner_user_id in inputs and forwards it to MongoDB persistence."""
    wf_path = _N8N_DIR / "workflow_5_final_persistence.json"
    assert wf_path.exists()

    with open(wf_path, "r", encoding="utf-8") as f:
        wf = json.load(f)

    trigger_node = next(n for n in wf["nodes"] if n["name"] == "When Executed by Another Workflow")
    val_names = [v["name"] for v in trigger_node["parameters"]["workflowInputs"]["values"]]
    assert "owner_user_id" in val_names, "Workflow 5 trigger inputs must include 'owner_user_id'"

    val_node = next(n for n in wf["nodes"] if n["name"] == "Validate Final Payload")
    js_code = val_node["parameters"]["jsCode"]
    assert "owner_user_id" in js_code, "Workflow 5 Validate Final Payload must handle owner_user_id"


def test_upstream_workflow_3_audit_and_owner_propagation():
    """Verify that Workflow 3 defines owner_user_id and forwards it to Workflow 4."""
    wf_path = _N8N_DIR / "workflow_3_medical_entity_standardization.json"
    assert wf_path.exists()

    with open(wf_path, "r", encoding="utf-8") as f:
        wf = json.load(f)

    wf4_node = next(n for n in wf["nodes"] if n.get("name") == "Execute Workflow 4")
    inputs = wf4_node["parameters"]["workflowInputs"]["value"]
    assert "owner_user_id" in inputs, "Workflow 3 must forward owner_user_id when calling Workflow 4"


def test_zero_hardcoded_n8n_pipeline_agent_as_owner_fallback():
    """Scans all workflow files to verify 'n8n_pipeline_agent' is never assigned as an owner value."""
    n8n_dir = _N8N_DIR
    for fpath in n8n_dir.glob("*.json"):
        content = fpath.read_text(encoding="utf-8")
        # Ensure n8n_pipeline_agent is not set as an owner fallback
        assert "owner_user_id || 'n8n_pipeline_agent'" not in content, f"Disallowed fallback found in {fpath.name}"
        assert 'owner_user_id: "n8n_pipeline_agent"' not in content, f"Hardcoded owner found in {fpath.name}"


# ═══════════════════════════════════════════════════════════════════════════════
# 2. Service & Webhook Orchestration Tests
# ═══════════════════════════════════════════════════════════════════════════════

def test_dispatch_payload_and_header_construction():
    """Verify that dispatch_workflow_6_clinical_interaction_screening constructs valid payload and headers."""
    async def _test():
        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = httpx.Response(
                status_code=200,
                json={"success": True, "status": "completed", "analysis_id": "TEST_ANALYSIS_123"},
                request=httpx.Request("POST", "http://localhost:5678/webhook/workflow-6-clinical-interaction-analysis")
            )

            res = await dispatch_workflow_6_clinical_interaction_screening(
                owner_user_id="USER_VALID_789",
                patient_id="PATIENT_EXT_456",
                report_id="REPORT_999",
                reconciliation_id="REC-TEST-001",
                evaluation_context="AUTHENTICATED_PATIENT",
                auth_header="Bearer test_token"
            )

            assert res["dispatched"] is True
            assert res["status"] == "completed"

            # Verify call args
            mock_post.assert_called_once()
            call_kwargs = mock_post.call_args.kwargs
            payload = call_kwargs["json"]
            headers = call_kwargs["headers"]

            assert payload["owner_user_id"] == "USER_VALID_789"
            assert payload["patient_id"] == "PATIENT_EXT_456"
            assert payload["report_id"] == "REPORT_999"
            assert payload["reconciliation_id"] == "REC-TEST-001"
            assert payload["evaluation_context"] == "AUTHENTICATED_PATIENT"
            assert payload["auto_persist"] is True

            assert headers["X-Owner-User-Id"] == "USER_VALID_789"
            assert headers["X-Patient-Id"] == "PATIENT_EXT_456"
            assert headers["X-Report-Id"] == "REPORT_999"
            assert headers["X-Evaluation-Context"] == "AUTHENTICATED_PATIENT"
            assert headers["Authorization"] == "Bearer test_token"

    run_async(_test)


def test_dispatch_adversarial_rejection_of_placeholder_owners():
    """Verify that placeholder owners ('n8n_pipeline_agent', 'mock_owner', empty) are rejected before HTTP dispatch."""
    async def _test():
        disallowed = ["n8n_pipeline_agent", "mock_owner", "test_owner", "unknown", "none", "null", ""]
        for bad_owner in disallowed:
            res = await dispatch_workflow_6_clinical_interaction_screening(
                owner_user_id=bad_owner,
                patient_id="PATIENT_123",
                report_id="REP_123"
            )
            assert res["dispatched"] is False
            assert res["status"] == "invalid_owner"
            assert "rejected" in res["error"].lower()

    run_async(_test)


def test_dispatch_graceful_handling_when_n8n_unreachable():
    """Verify that dispatch handles unreachable port gracefully without raising uncaught exception."""
    async def _test():
        res = await dispatch_workflow_6_clinical_interaction_screening(
            owner_user_id="USER_REAL_123",
            patient_id="PAT_123",
            report_id="REP_123",
            webhook_url_override="http://127.0.0.1:59999/unreachable-webhook",
            timeout_seconds=0.5
        )
        assert res["dispatched"] is False
        assert res["status"] == "n8n_unreachable"
        assert "error" in res

    run_async(_test)


def test_dispatch_graceful_handling_on_webhook_http_error():
    """Verify that dispatch handles non-200 webhook status gracefully without crashing."""
    async def _test():
        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = httpx.Response(
                status_code=500,
                text="Internal n8n workflow engine error",
                request=httpx.Request("POST", "http://localhost:5678/webhook/test")
            )

            res = await dispatch_workflow_6_clinical_interaction_screening(
                owner_user_id="USER_REAL_123",
                patient_id="PAT_123",
                report_id="REP_123"
            )
            assert res["dispatched"] is False
            assert res["status"] == "webhook_http_error"
            assert res["status_code"] == 500

    run_async(_test)


# ═══════════════════════════════════════════════════════════════════════════════
# 3. FastAPI Clinical Analysis Endpoint Security & Validation Tests
# ═══════════════════════════════════════════════════════════════════════════════

def test_endpoint_adversarial_rejection_of_n8n_pipeline_agent():
    """Verify that POST /api/v1/medication-safety/analysis rejects 'n8n_pipeline_agent' with 400 Bad Request."""
    async def _test():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post(
                "/api/v1/medication-safety/analysis",
                json={
                    "owner_user_id": "n8n_pipeline_agent",
                    "patient_id": "patient-001",
                    "evaluation_context": "AUTHENTICATED_PATIENT",
                },
                headers={
                    "X-Owner-User-Id": "n8n_pipeline_agent",
                }
            )
            assert resp.status_code == 400
            assert "placeholder and agent identities are strictly forbidden" in resp.text

    run_async(_test)


def test_endpoint_adversarial_rejection_of_missing_owner():
    """Verify that POST /api/v1/medication-safety/analysis rejects missing owner_user_id with 400."""
    async def _test():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post(
                "/api/v1/medication-safety/analysis",
                json={
                    "patient_id": "patient-001",
                    "evaluation_context": "AUTHENTICATED_PATIENT",
                }
            )
            assert resp.status_code == 400
            assert "Invalid owner_user_id" in resp.text

    run_async(_test)


def test_endpoint_cross_tenant_report_impersonation_defense():
    """Verify that POST /api/v1/medication-safety/analysis rejects requests where report_id belongs to another owner."""
    async def _test():
        # 1. Insert a temporary synthetic report document in MongoDB owned by legitimate_user
        rep_col = reports_collection()
        test_file_id = f"test_sec_rep_{ObjectId()}"
        legitimate_owner = "OWNER_LEGITIMATE_111"
        adversary_owner = "OWNER_ADVERSARY_999"

        await rep_col.insert_one({
            "file_id": test_file_id,
            "uid": legitimate_owner,
            "status": "processed",
            "original_filename": "secret_labs.pdf",
        })

        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                # Adversary attempts to evaluate interaction analysis claiming the legitimate user's report
                resp = await client.post(
                    "/api/v1/medication-safety/analysis",
                    json={
                        "owner_user_id": adversary_owner,
                        "patient_id": adversary_owner,
                        "report_id": test_file_id,
                        "evaluation_context": "AUTHENTICATED_PATIENT",
                    },
                    headers={
                        "X-Owner-User-Id": adversary_owner,
                    }
                )
                assert resp.status_code == 403
                assert "Forbidden: report" in resp.text
        finally:
            await rep_col.delete_one({"file_id": test_file_id})

    run_async(_test)


def test_endpoint_fail_closed_synthetic_context_skips_production_persistence():
    """Verify that evaluation_context='SYNTHETIC_FIXTURE' causes sync_status to skip production persistence."""
    async def _test():
        test_owner = f"synth_test_owner_{ObjectId()}"
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post(
                "/api/v1/medication-safety/analysis",
                json={
                    "owner_user_id": test_owner,
                    "patient_id": test_owner,
                    "synthetic_exposures": [
                        {"raw_name": "aspirin", "standardized_name": "aspirin", "rxnorm_code": "1191", "status": "CURRENTLY_PRESCRIBED"},
                        {"raw_name": "warfarin", "standardized_name": "warfarin", "rxnorm_code": "11289", "status": "CURRENTLY_PRESCRIBED"}
                    ],
                    "evaluation_context": "SYNTHETIC_FIXTURE",
                    "auto_persist": True
                },
                headers={
                    "X-Owner-User-Id": test_owner,
                }
            )
            assert resp.status_code == 200
            data = resp.json()
            assert data["evaluation_context"] == "SYNTHETIC_FIXTURE"
            assert data["sync_status"]["status"] == "skipped"
            assert data["sync_status"]["reason"] == "synthetic_or_disabled"

            # Verify 0 documents persisted to production collections
            count = await patient_interaction_analyses_collection().count_documents({"owner_user_id": test_owner})
            assert count == 0, "Synthetic execution must NEVER pollute patient_interaction_analyses collection"

    run_async(_test)


# ═══════════════════════════════════════════════════════════════════════════════
# 4. End-to-End Orchestration Simulation
# ═══════════════════════════════════════════════════════════════════════════════

def test_full_pipeline_reconciliation_and_workflow6_contract_flow():
    """
    Verifies the end-to-end flow:
    1. Post-report reconciliation produces authoritative snapshot & reconciliation_id.
    2. Workflow 6 execution contract dispatches to FastAPI analysis endpoint.
    3. Idempotent retries preserve identical analysis_id without duplicating records.
    4. Cleans up test fixtures thoroughly.
    """
    async def _test():
        test_tenant = f"test_e2e_tenant_{ObjectId()}"
        test_patient = test_tenant
        test_report = f"test_e2e_report_{ObjectId()}"
        rep_col = reports_collection()
        analyses_col = patient_interaction_analyses_collection()

        # Seed temporary report
        await rep_col.insert_one({
            "file_id": test_report,
            "uid": test_tenant,
            "status": "processed",
            "clean_text": "Patient taking Aspirin 81mg daily and Warfarin 5mg daily.",
        })

        try:
            # 1. Run reconciliation to get snapshot anchor
            from app.services.medication_reconciliation_service import reconcile_patient_medications
            rec_result = await reconcile_patient_medications(
                owner_user_id=test_tenant,
                patient_id=test_patient,
                synthetic_exposures=[
                    {"raw_name": "aspirin", "standardized_name": "aspirin", "rxnorm_code": "1191", "status": "CURRENTLY_PRESCRIBED"},
                    {"raw_name": "warfarin", "standardized_name": "warfarin", "rxnorm_code": "11289", "status": "CURRENTLY_PRESCRIBED"}
                ]
            )
            rec_id = rec_result.get("reconciliation_id")
            assert rec_id is not None

            # 2. Simulate Workflow 6 dispatch payload
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                resp1 = await client.post(
                    "/api/v1/medication-safety/analysis",
                    json={
                        "owner_user_id": test_tenant,
                        "patient_id": test_patient,
                        "report_id": test_report,
                        "reconciliation_id": rec_id,
                        "synthetic_exposures": [
                            {"raw_name": "aspirin", "standardized_name": "aspirin", "rxnorm_code": "1191", "status": "CURRENTLY_PRESCRIBED"},
                            {"raw_name": "warfarin", "standardized_name": "warfarin", "rxnorm_code": "11289", "status": "CURRENTLY_PRESCRIBED"}
                        ],
                        "evaluation_context": "AUTHENTICATED_PATIENT",
                        "auto_persist": True
                    },
                    headers={
                        "X-Owner-User-Id": test_tenant,
                    }
                )
                assert resp1.status_code == 200
                res1_data = resp1.json()
                analysis_id_1 = res1_data["analysis_id"]
                assert analysis_id_1 is not None

                # 3. Simulate identical Workflow 6 retry (idempotency check)
                resp2 = await client.post(
                    "/api/v1/medication-safety/analysis",
                    json={
                        "owner_user_id": test_tenant,
                        "patient_id": test_patient,
                        "report_id": test_report,
                        "reconciliation_id": rec_id,
                        "synthetic_exposures": [
                            {"raw_name": "aspirin", "standardized_name": "aspirin", "rxnorm_code": "1191", "status": "CURRENTLY_PRESCRIBED"},
                            {"raw_name": "warfarin", "standardized_name": "warfarin", "rxnorm_code": "11289", "status": "CURRENTLY_PRESCRIBED"}
                        ],
                        "evaluation_context": "AUTHENTICATED_PATIENT",
                        "auto_persist": True
                    },
                    headers={
                        "X-Owner-User-Id": test_tenant,
                    }
                )
                assert resp2.status_code == 200
                res2_data = resp2.json()
                analysis_id_2 = res2_data["analysis_id"]

                # Analysis ID must match deterministically
                assert analysis_id_1 == analysis_id_2, "Retrying with identical snapshot anchor must produce identical analysis_id"

        finally:
            # Strict cleanup
            await rep_col.delete_one({"file_id": test_report})
            await analyses_col.delete_many({"owner_user_id": test_tenant})
            await interaction_audit_logs_collection().delete_many({"owner_user_id": test_tenant})
            driver = get_neo4j_driver()
            if driver:
                try:
                    driver.verify_connectivity()
                    with driver.session() as session:
                        session.run(
                            "MATCH (a:PatientInteractionAnalysis {owner_user_id: $owner}) DETACH DELETE a",
                            {"owner": test_tenant}
                        )
                except Exception:
                    pass

    run_async(_test)

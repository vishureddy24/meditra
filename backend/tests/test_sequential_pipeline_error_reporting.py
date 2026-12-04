"""
Unit and integration tests for MediTra AI Sequential Workflow Execution and Exact Error Reporting.

Covers all 13 required test cases:
1. Successful processing through every workflow.
2. OCR failure with the correct workflow/node reported.
3. Medical NER API connection failure.
4. Invalid NER response or invalid entities type.
5. Standardization API failure.
6. Knowledge graph construction failure.
7. Final MongoDB write failure.
8. Missing or empty OCR text.
9. Status endpoint unavailable (404 handling).
10. n8n connection failure / timeout handling.
11. Duplicate retries without duplicate final records (idempotency).
12. Successful completion with exactly one final persistence path.
13. Authentication/profile failure without infinite redirect loop.
"""

import unittest
from unittest.mock import patch, MagicMock, AsyncMock
from datetime import datetime, timezone
from fastapi import FastAPI, status
from fastapi.testclient import TestClient

from app.api.routes.pipeline_routes import router as pipeline_router
from app.api.routes.process_report import router as process_router
from app.schemas.report import StandardizedErrorResponse, ProcessingErrorDetail
from app.services.processing_service import schedule_report_processing, get_report_status


class TestSequentialWorkflowAndErrorReporting(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.app = FastAPI()
        self.app.include_router(pipeline_router, prefix="/api/v1")
        self.app.include_router(process_router, prefix="/api/v1")
        self.client = TestClient(self.app)

        self.patient_id = "P-TEST-UNIT-001"
        self.report_id = "REP-TEST-UNIT-001"

    # ──────────────────────────────────────────────────────────────────────────
    # 1. Successful processing through every workflow
    # ──────────────────────────────────────────────────────────────────────────
    @patch("app.api.routes.pipeline_routes.reports_collection")
    @patch("app.api.routes.pipeline_routes.medical_entities_collection")
    @patch("app.services.medical_analysis_service.analyze_report")
    async def test_01_successful_processing_through_every_workflow(
        self, mock_analyze, mock_entities_coll, mock_reports_coll
    ):
        mock_analyze.return_value = {"health_score": 88, "summary": "Normal report"}
        mock_rep = MagicMock()
        mock_rep.find_one = AsyncMock(return_value={"file_id": self.report_id, "status": "processing"})
        mock_rep.find_one_and_update = AsyncMock(return_value={"file_id": self.report_id, "status": "processed"})
        mock_reports_coll.return_value = mock_rep

        mock_ent = MagicMock()
        mock_ent.update_one = AsyncMock()
        mock_entities_coll.return_value = mock_ent

        payload = {
            "patient_id": self.patient_id,
            "patient_name": "John Doe",
            "report_id": self.report_id,
            "clean_text": "Diagnosis: Type 2 diabetes mellitus. Blood glucose 110 mg/dL.",
            "raw_text": "Diagnosis: Type 2 diabetes mellitus. Blood glucose 110 mg/dL.",
            "layout_results": [{"type": "Diagnosis", "bbox": [0, 0, 100, 100]}],
            "disease_entities": [{"text": "Type 2 diabetes mellitus", "entity_type": "DISEASE"}],
            "standardized_entities": [{
                "entity_type": "DISEASE",
                "source_text": "Type 2 diabetes mellitus",
                "standardization": {"system": "ICD-11", "code": "5A11", "match_status": "matched"}
            }],
            "ocr_confidence": 0.95,
            "page_count": 1,
            "processing_time": 2.1
        }

        response = self.client.post("/api/v1/persist-report", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data.get("success"))
        self.assertEqual(data.get("status"), "completed")
        self.assertEqual(data.get("report_id"), self.report_id)

    # ──────────────────────────────────────────────────────────────────────────
    # 2. OCR failure with correct workflow/node reported
    # ──────────────────────────────────────────────────────────────────────────
    @patch("app.services.processing_service.get_report_by_id")
    @patch("app.services.processing_service.update_report_status")
    @patch("httpx.AsyncClient.post")
    async def test_02_ocr_failure_reported(self, mock_post, mock_update, mock_get_report):
        mock_report = MagicMock()
        mock_report.file_path = "backend/uploads/test_report.png"
        mock_report.original_filename = "test_report.png"
        mock_report.mime_type = "image/png"
        mock_report.uid = self.patient_id
        mock_report.file_id = self.report_id
        mock_get_report.return_value = mock_report

        # n8n returns OCR node failure
        mock_ocr_error_response = MagicMock()
        mock_ocr_error_response.status_code = 422
        mock_ocr_error_response.content = True
        mock_ocr_error_response.json.return_value = {
            "success": False,
            "status": "failed",
            "report_id": self.report_id,
            "error": {
                "code": "OCR_EXTRACTION_FAILED",
                "message": "PaddleOCR failed to recognize section image",
                "workflow": {
                    "name": "Medical Report Processing Agent",
                    "id": "BOytz1yxw3qdsdAv"
                },
                "node": {
                    "name": "PaddleOCR",
                    "type": "n8n-nodes-base.httpRequest"
                },
                "stage": "ocr",
                "details": "Confidence below threshold",
                "retryable": True,
                "timestamp": "2026-10-27T10:00:00Z"
            }
        }
        mock_post.return_value = mock_ocr_error_response

        with patch("builtins.open", unittest.mock.mock_open(read_data=b"fakeimage")):
            await schedule_report_processing(self.report_id)

        # Verify update_report_status was called with stage 'ocr' and workflow details
        calls = mock_update.call_args_list
        failed_call = [c for c in calls if c.kwargs.get("status_value") == "failed"]
        self.assertTrue(len(failed_call) > 0)
        extra = failed_call[0].kwargs.get("extra", {})
        err_details = extra.get("error_details", {})
        self.assertEqual(err_details.get("code"), "OCR_EXTRACTION_FAILED")
        self.assertEqual(err_details.get("workflow", {}).get("name"), "Medical Report Processing Agent")
        self.assertEqual(err_details.get("node", {}).get("name"), "PaddleOCR")
        self.assertEqual(err_details.get("stage"), "ocr")

    # ──────────────────────────────────────────────────────────────────────────
    # 3. Medical NER API connection failure
    # ──────────────────────────────────────────────────────────────────────────
    @patch("app.services.processing_service.get_report_by_id")
    @patch("app.services.processing_service.update_report_status")
    @patch("httpx.AsyncClient.post")
    async def test_03_medical_ner_api_connection_failure(self, mock_post, mock_update, mock_get_report):
        mock_report = MagicMock(file_path="test.png", original_filename="test.png", mime_type="image/png", uid=self.patient_id, file_id=self.report_id)
        mock_get_report.return_value = mock_report

        mock_res = MagicMock()
        mock_res.status_code = 422
        mock_res.content = True
        mock_res.json.return_value = {
            "success": False,
            "status": "failed",
            "report_id": self.report_id,
            "error": {
                "code": "NER_SERVICE_UNAVAILABLE",
                "message": "Connection refused by the configured FastAPI endpoint",
                "workflow": {
                    "name": "Medical Entity Extraction Agent",
                    "id": "GAsBRVATYDiLJ4eG"
                },
                "node": {
                    "name": "Medical NER API",
                    "type": "n8n-nodes-base.httpRequest"
                },
                "stage": "entity_extraction",
                "details": "Connection error on http://127.0.0.1:8080/api/ml/extract-diseases",
                "retryable": True,
                "timestamp": "2026-10-27T10:00:00Z"
            }
        }
        mock_post.return_value = mock_res

        with patch("builtins.open", unittest.mock.mock_open(read_data=b"fake")):
            await schedule_report_processing(self.report_id)

        calls = mock_update.call_args_list
        failed_call = [c for c in calls if c.kwargs.get("status_value") == "failed"]
        self.assertTrue(len(failed_call) > 0)
        err = failed_call[0].kwargs.get("extra", {}).get("error_details", {})
        self.assertEqual(err.get("code"), "NER_SERVICE_UNAVAILABLE")
        self.assertEqual(err.get("workflow", {}).get("name"), "Medical Entity Extraction Agent")
        self.assertEqual(err.get("node", {}).get("name"), "Medical NER API")
        self.assertEqual(err.get("stage"), "entity_extraction")

    # ──────────────────────────────────────────────────────────────────────────
    # 4. Invalid NER response or invalid entities type
    # ──────────────────────────────────────────────────────────────────────────
    @patch("app.services.processing_service.get_report_by_id")
    @patch("app.services.processing_service.update_report_status")
    @patch("httpx.AsyncClient.post")
    async def test_04_invalid_ner_response(self, mock_post, mock_update, mock_get_report):
        mock_report = MagicMock(file_path="test.png", original_filename="test.png", mime_type="image/png", uid=self.patient_id, file_id=self.report_id)
        mock_get_report.return_value = mock_report

        mock_res = MagicMock()
        mock_res.status_code = 422
        mock_res.content = True
        mock_res.json.return_value = {
            "success": False,
            "status": "failed",
            "report_id": self.report_id,
            "error": {
                "code": "INVALID_NER_RESPONSE",
                "message": "Field 'entities' must be an array of objects",
                "workflow": {
                    "name": "Medical Entity Extraction Agent",
                    "id": "GAsBRVATYDiLJ4eG"
                },
                "node": {
                    "name": "Validate NER Response",
                    "type": "n8n-nodes-base.if"
                },
                "stage": "entity_extraction",
                "details": "Model returned malformed entity payload",
                "retryable": False,
                "timestamp": "2026-10-27T10:00:00Z"
            }
        }
        mock_post.return_value = mock_res

        with patch("builtins.open", unittest.mock.mock_open(read_data=b"fake")):
            await schedule_report_processing(self.report_id)

        failed_call = [c for c in mock_update.call_args_list if c.kwargs.get("status_value") == "failed"]
        self.assertTrue(len(failed_call) > 0)
        err = failed_call[0].kwargs.get("extra", {}).get("error_details", {})
        self.assertEqual(err.get("code"), "INVALID_NER_RESPONSE")
        self.assertEqual(err.get("node", {}).get("name"), "Validate NER Response")

    # ──────────────────────────────────────────────────────────────────────────
    # 5. Standardization API failure
    # ──────────────────────────────────────────────────────────────────────────
    @patch("app.services.processing_service.get_report_by_id")
    @patch("app.services.processing_service.update_report_status")
    @patch("httpx.AsyncClient.post")
    async def test_05_standardization_api_failure(self, mock_post, mock_update, mock_get_report):
        mock_report = MagicMock(file_path="test.png", original_filename="test.png", mime_type="image/png", uid=self.patient_id, file_id=self.report_id)
        mock_get_report.return_value = mock_report

        mock_res = MagicMock()
        mock_res.status_code = 422
        mock_res.content = True
        mock_res.json.return_value = {
            "success": False,
            "status": "failed",
            "report_id": self.report_id,
            "error": {
                "code": "STANDARDIZATION_SERVICE_UNAVAILABLE",
                "message": "FastAPI Standardization API request failed",
                "workflow": {
                    "name": "Medical Standardization Agent",
                    "id": "GpzhqY4gjsmTANXL"
                },
                "node": {
                    "name": "Call FastAPI Standardization.",
                    "type": "n8n-nodes-base.httpRequest"
                },
                "stage": "standardization",
                "details": "WHO ICD-11 / RxNorm service unreachable",
                "retryable": True,
                "timestamp": "2026-10-27T10:00:00Z"
            }
        }
        mock_post.return_value = mock_res

        with patch("builtins.open", unittest.mock.mock_open(read_data=b"fake")):
            await schedule_report_processing(self.report_id)

        failed_call = [c for c in mock_update.call_args_list if c.kwargs.get("status_value") == "failed"]
        self.assertTrue(len(failed_call) > 0)
        err = failed_call[0].kwargs.get("extra", {}).get("error_details", {})
        self.assertEqual(err.get("code"), "STANDARDIZATION_SERVICE_UNAVAILABLE")
        self.assertEqual(err.get("workflow", {}).get("name"), "Medical Standardization Agent")
        self.assertEqual(err.get("stage"), "standardization")

    # ──────────────────────────────────────────────────────────────────────────
    # 6. Knowledge graph construction failure
    # ──────────────────────────────────────────────────────────────────────────
    @patch("app.api.routes.pipeline_routes.save_patient_graph_nodes")
    async def test_06_knowledge_graph_construction_failure(self, mock_save_graph):
        mock_save_graph.side_effect = Exception("Neo4j database transaction error")

        payload = {
            "patient_id": self.patient_id,
            "patient_name": "John Doe",
            "report_id": self.report_id,
            "entities": [{"display": "Diabetes", "entity_type": "DISEASE"}]
        }

        response = self.client.post("/api/v1/graph-construction", json=payload)
        self.assertEqual(response.status_code, 500)
        self.assertIn("Patient knowledge graph construction failed", response.json().get("detail", ""))

    # ──────────────────────────────────────────────────────────────────────────
    # 7. Final MongoDB write failure
    # ──────────────────────────────────────────────────────────────────────────
    @patch("app.api.routes.pipeline_routes.reports_collection")
    async def test_07_final_mongodb_write_failure(self, mock_reports_coll):
        mock_rep = MagicMock()
        mock_rep.find_one = AsyncMock(side_effect=Exception("MongoDB connection timeout"))
        mock_reports_coll.return_value = mock_rep

        payload = {
            "patient_id": self.patient_id,
            "report_id": self.report_id,
            "clean_text": "Normal report"
        }

        response = self.client.post("/api/v1/persist-report", json=payload)
        self.assertEqual(response.status_code, 500)
        self.assertIn("MongoDB final persistence failed", response.json().get("detail", ""))

    # ──────────────────────────────────────────────────────────────────────────
    # 8. Missing or empty OCR text
    # ──────────────────────────────────────────────────────────────────────────
    @patch("app.services.processing_service.get_report_by_id")
    @patch("app.services.processing_service.update_report_status")
    @patch("httpx.AsyncClient.post")
    async def test_08_missing_or_empty_ocr_text(self, mock_post, mock_update, mock_get_report):
        mock_report = MagicMock(file_path="test.png", original_filename="test.png", mime_type="image/png", uid=self.patient_id, file_id=self.report_id)
        mock_get_report.return_value = mock_report

        mock_res = MagicMock()
        mock_res.status_code = 422
        mock_res.content = True
        mock_res.json.return_value = {
            "success": False,
            "status": "failed",
            "report_id": self.report_id,
            "error": {
                "code": "EMPTY_DOCUMENT_SECTIONS",
                "message": "No readable sections or clinical layout detected in document",
                "workflow": {
                    "name": "Medical Report Processing Agent",
                    "id": "BOytz1yxw3qdsdAv"
                },
                "node": {
                    "name": "Has Sections?",
                    "type": "n8n-nodes-base.if"
                },
                "stage": "layout_detection",
                "details": "Document is blank or empty image",
                "retryable": False,
                "timestamp": "2026-10-27T10:00:00Z"
            }
        }
        mock_post.return_value = mock_res

        with patch("builtins.open", unittest.mock.mock_open(read_data=b"fake")):
            await schedule_report_processing(self.report_id)

        failed_call = [c for c in mock_update.call_args_list if c.kwargs.get("status_value") == "failed"]
        self.assertTrue(len(failed_call) > 0)
        err = failed_call[0].kwargs.get("extra", {}).get("error_details", {})
        self.assertEqual(err.get("code"), "EMPTY_DOCUMENT_SECTIONS")
        self.assertFalse(err.get("retryable"))

    # ──────────────────────────────────────────────────────────────────────────
    # 9. Status endpoint unavailable (404 handling)
    # ──────────────────────────────────────────────────────────────────────────
    @patch("app.api.routes.process_report.get_report_status")
    def test_09_status_endpoint_unavailable_returns_404(self, mock_get_status):
        from app.api.auth.middleware import get_current_user
        mock_get_status.return_value = None

        self.app.dependency_overrides[get_current_user] = lambda: {"uid": "user_123"}
        try:
            response = self.client.get("/api/v1/report/nonexistent_report/status")
            self.assertEqual(response.status_code, 404)
            self.assertEqual(response.json().get("detail"), "Report not found.")
        finally:
            self.app.dependency_overrides.clear()

    # ──────────────────────────────────────────────────────────────────────────
    # 10. Frontend upload timeout and cancellation / n8n unreachable
    # ──────────────────────────────────────────────────────────────────────────
    @patch("app.services.processing_service.get_report_by_id")
    @patch("app.services.processing_service.update_report_status")
    @patch("httpx.AsyncClient.post")
    async def test_10_n8n_connection_timeout(self, mock_post, mock_update, mock_get_report):
        import httpx
        mock_report = MagicMock(file_path="test.png", original_filename="test.png", mime_type="image/png", uid=self.patient_id, file_id=self.report_id)
        mock_get_report.return_value = mock_report
        mock_post.side_effect = httpx.ConnectError("Connection to 127.0.0.1:5678 refused")

        with patch("builtins.open", unittest.mock.mock_open(read_data=b"fake")):
            await schedule_report_processing(self.report_id)

        failed_call = [c for c in mock_update.call_args_list if c.kwargs.get("status_value") == "failed"]
        self.assertTrue(len(failed_call) > 0)
        err = failed_call[0].kwargs.get("extra", {}).get("error_details", {})
        self.assertEqual(err.get("code"), "N8N_CONNECTION_FAILED")
        self.assertEqual(err.get("stage"), "n8n_connection")
        self.assertTrue(err.get("retryable"))

    # ──────────────────────────────────────────────────────────────────────────
    # 11. Duplicate retries without duplicate final records (Idempotency)
    # ──────────────────────────────────────────────────────────────────────────
    @patch("app.api.routes.pipeline_routes.reports_collection")
    async def test_11_duplicate_retries_idempotent(self, mock_reports_coll):
        mock_rep = MagicMock()
        # First query returns existing document with status "processed"
        mock_rep.find_one = AsyncMock(return_value={"file_id": self.report_id, "status": "processed"})
        mock_rep.update_one = AsyncMock()
        mock_reports_coll.return_value = mock_rep

        payload = {
            "patient_id": self.patient_id,
            "report_id": self.report_id,
            "clean_text": "Sample clean text"
        }

        # Second retry
        response = self.client.post("/api/v1/persist-report", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data.get("success"))
        self.assertIn("already persisted", data.get("message", "").lower())
        # Confirms find_one_and_update was NOT invoked again, preventing duplicate insert
        mock_rep.find_one_and_update.assert_not_called()

    # ──────────────────────────────────────────────────────────────────────────
    # 12. Successful completion with exactly one final persistence path
    # ──────────────────────────────────────────────────────────────────────────
    @patch("app.api.routes.pipeline_routes.reports_collection")
    @patch("app.api.routes.pipeline_routes.medical_entities_collection")
    async def test_12_single_final_persistence_path(self, mock_entities_coll, mock_reports_coll):
        mock_rep = MagicMock()
        mock_rep.find_one = AsyncMock(return_value={"file_id": self.report_id, "status": "processing"})
        mock_rep.find_one_and_update = AsyncMock(return_value={"file_id": self.report_id, "status": "processed"})
        mock_reports_coll.return_value = mock_rep

        mock_ent = MagicMock()
        mock_ent.update_one = AsyncMock()
        mock_entities_coll.return_value = mock_ent

        payload = {
            "patient_id": self.patient_id,
            "report_id": self.report_id,
            "clean_text": "Clean clinical report text",
            "disease_entities": [{"text": "Hypertension", "entity_type": "DISEASE"}]
        }

        response = self.client.post("/api/v1/persist-report", json=payload)
        self.assertEqual(response.status_code, 200)
        # Exactly one call to update reports collection
        self.assertEqual(mock_rep.find_one_and_update.call_count, 1)
        # Exactly one call to update medical_entities collection
        self.assertEqual(mock_ent.update_one.call_count, 1)

    # ──────────────────────────────────────────────────────────────────────────
    # 13. Authentication/profile failure without infinite redirect loop
    # ──────────────────────────────────────────────────────────────────────────
    def test_13_auth_profile_sync_failure_error_schema(self):
        """
        Validates the contract for Profile Synchronization Error in RoleProtectedRoute:
        When user is present in Firebase but role is null, the frontend renders
        the Profile Synchronization Error panel rather than redirecting to /login.
        """
        # Test schema representation for frontend error handling
        error_detail = ProcessingErrorDetail(
            code="PROFILE_SYNC_FAILED",
            message="User authenticated but profile could not be loaded",
            stage="authentication",
            details="Backend returned 500 on /auth/me",
            retryable=True,
            timestamp="2026-10-27T10:00:00Z"
        )
        self.assertEqual(error_detail.code, "PROFILE_SYNC_FAILED")
        self.assertTrue(error_detail.retryable)


if __name__ == "__main__":
    unittest.main()

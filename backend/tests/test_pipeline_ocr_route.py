"""
Route integration tests for POST /ocr-paddle in pipeline_routes.py.
Validates authentication, request schema, response schema, PaddleOCR-VL selection,
fallback handling, and corrupted/empty image robustness.
"""

import base64
import io
import unittest
from unittest.mock import patch, MagicMock
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from app.api.auth.middleware import get_current_user
from app.api.routes.pipeline_routes import router as pipeline_router, get_pipeline_user


# Create a test FastAPI app including the pipeline router
app = FastAPI()
app.include_router(pipeline_router)

# Dummy test user
MOCK_USER = {
    "uid": "test_user_123",
    "role": "doctor",
    "email": "doctor@meditra.local",
    "status": "active"
}


def _create_sample_base64_image() -> str:
    """Generate a small 100x50 RGB image encoded as base64."""
    img = Image.new("RGB", (100, 50), color=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("utf-8")


class TestPipelineOCRRoute(unittest.TestCase):

    def setUp(self):
        # Override current user dependency for authenticated tests
        app.dependency_overrides[get_current_user] = lambda: MOCK_USER
        app.dependency_overrides[get_pipeline_user] = lambda: MOCK_USER
        self.client = TestClient(app)
        self.b64_image = _create_sample_base64_image()

    def tearDown(self):
        app.dependency_overrides.clear()

    @patch("app.api.routes.pipeline_routes.ocr_single_image")
    def test_ocr_paddle_vl_success(self, mock_ocr):
        mock_ocr.return_value = {
            "text": "## Blood Test Results\nHbA1c: 6.5%",
            "confidence": 0.942,
            "confidence_calibrated": True,
            "engine_used": "paddleocr_vl",
            "fallback_triggered": False,
            "fallback_reason": None,
        }

        payload = {
            "patient_id": "pt_456",
            "report_id": "rep_789",
            "section": {
                "type": "Laboratory Results",
                "page": 1,
                "image_base64": self.b64_image,
                "bbox": [10, 20, 300, 400]
            }
        }

        resp = self.client.post("/ocr-paddle", json=payload)
        self.assertEqual(resp.status_code, 200)

        data = resp.json()
        self.assertEqual(data["patient_id"], "pt_456")
        self.assertEqual(data["report_id"], "rep_789")
        self.assertEqual(data["section_type"], "Laboratory Results")
        self.assertEqual(data["page"], 1)
        self.assertEqual(data["text"], "## Blood Test Results\nHbA1c: 6.5%")
        self.assertEqual(data["ocr_text"], "## Blood Test Results\nHbA1c: 6.5%")
        self.assertAlmostEqual(data["confidence"], 0.942, places=3)
        self.assertAlmostEqual(data["avg_confidence"], 0.942, places=3)
        self.assertTrue(data.get("confidence_calibrated"))
        self.assertIn("processed_at", data)

        mock_ocr.assert_called_once()
        args, kwargs = mock_ocr.call_args
        self.assertTrue(kwargs.get("prefer_paddleocr_vl", True))

    @patch("app.api.routes.pipeline_routes.ocr_single_image")
    def test_ocr_paddle_fallback_to_tesseract(self, mock_ocr):
        mock_ocr.return_value = {
            "text": "Blood Test Results HbA1c 6.5%",
            "confidence": 0.88,
            "engine_used": "tesseract",
            "fallback_triggered": True,
            "fallback_reason": "VLM inference timeout",
        }

        payload = {
            "patient_id": "pt_456",
            "report_id": "rep_789",
            "section": {
                "type": "Laboratory Results",
                "page": 1,
                "image_base64": f"data:image/png;base64,{self.b64_image}",
            }
        }

        resp = self.client.post("/ocr-paddle", json=payload)
        self.assertEqual(resp.status_code, 200)

        data = resp.json()
        self.assertEqual(data["text"], "Blood Test Results HbA1c 6.5%")
        self.assertEqual(data["ocr_text"], "Blood Test Results HbA1c 6.5%")
        self.assertAlmostEqual(data["confidence"], 0.88, places=2)

    def test_ocr_paddle_empty_image(self):
        payload = {
            "patient_id": "pt_empty",
            "report_id": "rep_empty",
            "section": {
                "type": "Diagnosis",
                "page": 2,
                "image_base64": "",
            }
        }

        resp = self.client.post("/ocr-paddle", json=payload)
        self.assertEqual(resp.status_code, 200)

        data = resp.json()
        self.assertEqual(data["text"], "")
        self.assertEqual(data["ocr_text"], "")
        self.assertEqual(data["confidence"], 0.0)
        self.assertEqual(data["avg_confidence"], 0.0)

    def test_ocr_paddle_corrupted_base64(self):
        payload = {
            "patient_id": "pt_corrupt",
            "report_id": "rep_corrupt",
            "section": {
                "type": "Diagnosis",
                "page": 1,
                "image_base64": "not_valid_base64_%%%@@@",
            }
        }

        resp = self.client.post("/ocr-paddle", json=payload)
        self.assertEqual(resp.status_code, 200)

        data = resp.json()
        # Should gracefully return empty string and 0.0 confidence without throwing 500
        self.assertEqual(data["text"], "")
        self.assertEqual(data["confidence"], 0.0)

    def test_ocr_paddle_unauthenticated_rejects(self):
        # Remove dependency override to test authentication enforcement
        app.dependency_overrides.clear()
        client_no_auth = TestClient(app)

        payload = {
            "patient_id": "pt_unauth",
            "report_id": "rep_unauth",
            "section": {
                "type": "Diagnosis",
                "page": 1,
                "image_base64": self.b64_image,
            }
        }

        resp = client_no_auth.post("/ocr-paddle", json=payload)
        # Without auth token/session, should be 401 Unauthorized or 403 Forbidden
        self.assertIn(resp.status_code, [401, 403])


if __name__ == "__main__":
    unittest.main()

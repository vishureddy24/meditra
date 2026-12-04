"""
API integration tests for Workflow 3: Medical Standardization Agent endpoints.
"""

import unittest
from unittest.mock import patch, MagicMock
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.api.routes.standardization_routes import router as standardization_router

app = FastAPI()
app.include_router(standardization_router)
client = TestClient(app)


class TestStandardizationAPI(unittest.TestCase):

    def test_single_entity_endpoint_validation_error_empty_text(self):
        resp = client.post(
            "/api/v1/standardization/entity",
            json={"entity_type": "DISEASE", "text": "   "}
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("Entity text cannot be empty", resp.json()["detail"])

    @patch("app.api.routes.standardization_routes.standardize_single_entity")
    def test_single_entity_endpoint_success(self, mock_std):
        mock_std.return_value = {
            "entity_type": "DISEASE",
            "source_text": "Type 2 diabetes",
            "source_confidence": 0.95,
            "standardization": {
                "system": "ICD-11",
                "code": "5A11",
                "display": "Type 2 diabetes mellitus",
                "uri": "http://id.who.int/icd/release/11/2026-01/mms/119724091",
                "source_text": "Type 2 diabetes",
                "match_status": "matched",
                "candidates": None,
                "error_message": None
            }
        }
        resp = client.post(
            "/api/v1/standardization/entity",
            json={"entity_type": "DISEASE", "text": "Type 2 diabetes"}
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["entity_type"], "DISEASE")
        self.assertEqual(data["standardization"]["code"], "5A11")
        self.assertEqual(data["standardization"]["match_status"], "matched")

    def test_batch_endpoint_missing_patient_id(self):
        resp = client.post(
            "/api/v1/standardization",
            json={
                "patient_id": "",
                "report_id": "rep_101",
                "entities": [{"text": "Metformin", "entity_type": "MEDICINE"}]
            }
        )
        self.assertEqual(resp.status_code, 400)

    @patch("app.api.routes.standardization_routes.save_standardized_entities_to_db")
    @patch("app.api.routes.standardization_routes.standardize_batch_entities")
    def test_batch_endpoint_success(self, mock_batch, mock_db):
        mock_batch.return_value = {
            "patient_id": "pat_123",
            "patient_name": "Test Patient",
            "report_id": "rep_456",
            "results": [
                {
                    "entity_type": "DISEASE",
                    "source_text": "Hypertension",
                    "source_confidence": 0.89,
                    "standardization": {
                        "system": "ICD-11",
                        "code": "BA00.Z",
                        "display": "Essential hypertension",
                        "uri": None,
                        "source_text": "Hypertension",
                        "match_status": "matched",
                        "candidates": None,
                        "error_message": None
                    }
                },
                {
                    "entity_type": "MEDICINE",
                    "source_text": "Lisinopril 10mg",
                    "source_confidence": 0.95,
                    "standardization": {
                        "system": "RxNorm",
                        "code": "314076",
                        "display": "lisinopril 10 MG Oral Tablet",
                        "uri": None,
                        "source_text": "Lisinopril 10mg",
                        "match_status": "matched",
                        "candidates": None,
                        "error_message": None
                    }
                },
                {
                    "entity_type": "LAB_TEST",
                    "source_text": "Serum creatinine",
                    "source_confidence": 0.91,
                    "standardization": {
                        "system": "LOINC",
                        "code": "2160-0",
                        "display": "Creatinine [Mass/volume] in Serum or Plasma",
                        "uri": "https://loinc.org/2160-0",
                        "source_text": "Serum creatinine",
                        "match_status": "matched",
                        "candidates": None,
                        "error_message": None
                    }
                }
            ]
        }

        resp = client.post(
            "/api/v1/standardization",
            json={
                "patient_id": "pat_123",
                "patient_name": "Test Patient",
                "report_id": "rep_456",
                "entities": [
                    {"text": "Hypertension", "entity_type": "DISEASE", "confidence": 0.89},
                    {"text": "Lisinopril 10mg", "entity_type": "MEDICINE", "confidence": 0.95},
                    {"text": "Serum creatinine", "entity_type": "LAB_TEST", "confidence": 0.91}
                ]
            }
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["patient_id"], "pat_123")
        self.assertEqual(len(data["results"]), 3)
        self.assertEqual(data["results"][0]["standardization"]["system"], "ICD-11")
        self.assertEqual(data["results"][1]["standardization"]["system"], "RxNorm")
        self.assertEqual(data["results"][2]["standardization"]["system"], "LOINC")


if __name__ == "__main__":
    unittest.main()

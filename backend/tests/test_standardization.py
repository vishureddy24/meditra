"""
Unit tests for Medical Standardization Orchestrator & API Endpoints.
"""

import unittest
from unittest.mock import patch
from app.services.standardization_service import (
    standardize_single_entity,
    standardize_batch_entities,
)


class TestStandardizationOrchestrator(unittest.TestCase):

    @patch("app.services.standardization_service.search_icd11_disease")
    def test_disease_entity_routing(self, mock_icd11):
        mock_icd11.return_value = {
            "system": "ICD-11",
            "code": "5A11",
            "display": "Type 2 diabetes mellitus",
            "uri": "http://id.who.int/icd/release/11/2026-01/mms/119724091",
            "source_text": "type 2 diabetes mellitus",
            "match_status": "matched"
        }

        res = standardize_single_entity("DISEASE", "type 2 diabetes mellitus", confidence=0.92)
        self.assertEqual(res["entity_type"], "DISEASE")
        self.assertEqual(res["source_text"], "type 2 diabetes mellitus")
        self.assertEqual(res["source_confidence"], 0.92)
        self.assertEqual(res["standardization"]["system"], "ICD-11")
        self.assertEqual(res["standardization"]["code"], "5A11")

    @patch("app.services.standardization_service.search_rxnorm_medicine")
    def test_medicine_entity_routing(self, mock_rxnorm):
        mock_rxnorm.return_value = {
            "system": "RxNorm",
            "code": "1191",
            "display": "aspirin",
            "source_text": "aspirin",
            "match_status": "matched"
        }

        res = standardize_single_entity("MEDICINE", "aspirin", confidence=0.95)
        self.assertEqual(res["entity_type"], "MEDICINE")
        self.assertEqual(res["standardization"]["system"], "RxNorm")
        self.assertEqual(res["standardization"]["code"], "1191")

    @patch("app.services.standardization_service.search_loinc_lab_test")
    def test_lab_test_entity_routing(self, mock_loinc):
        mock_loinc.return_value = {
            "system": "LOINC",
            "code": "2345-7",
            "display": "Glucose [Mass/volume] in Blood",
            "source_text": "glucose",
            "match_status": "matched"
        }

        res = standardize_single_entity("LAB_TEST", "glucose", confidence=0.88)
        self.assertEqual(res["entity_type"], "LAB_TEST")
        self.assertEqual(res["standardization"]["system"], "LOINC")
        self.assertEqual(res["standardization"]["code"], "2345-7")

    @patch("app.services.standardization_service.search_icd11_disease")
    @patch("app.services.standardization_service.search_rxnorm_medicine")
    def test_multiple_entities_batch(self, mock_rxnorm, mock_icd11):
        mock_icd11.return_value = {
            "system": "ICD-11",
            "code": "5A11",
            "display": "Type 2 diabetes mellitus",
            "source_text": "type 2 diabetes mellitus",
            "match_status": "matched"
        }
        mock_rxnorm.return_value = {
            "system": "RxNorm",
            "code": "1191",
            "display": "aspirin",
            "source_text": "aspirin",
            "match_status": "matched"
        }

        entities = [
            {"text": "type 2 diabetes mellitus", "confidence": 0.87, "entity_type": "DISEASE"},
            {"text": "aspirin", "confidence": 0.90, "entity_type": "MEDICINE"}
        ]

        batch_res = standardize_batch_entities(
            patient_id="P-1001",
            patient_name="John Doe",
            report_id="R-1001",
            entities=entities
        )

        self.assertEqual(batch_res["patient_id"], "P-1001")
        self.assertEqual(len(batch_res["results"]), 2)
        self.assertEqual(batch_res["results"][0]["standardization"]["system"], "ICD-11")
        self.assertEqual(batch_res["results"][1]["standardization"]["system"], "RxNorm")

    def test_unsupported_entity_type(self, *args):
        res = standardize_single_entity("UNKNOWN_TYPE_XYZ", "random text")
        self.assertIn(res["standardization"]["system"], ["UNSUPPORTED", "NOT_APPLICABLE"])
        self.assertIn(res["standardization"]["match_status"], ["not_found", "not_applicable"])

    def test_empty_entity_list(self, *args):
        batch_res = standardize_batch_entities("P-1001", "John", "R-1001", [])
        self.assertEqual(batch_res["patient_id"], "P-1001")
        self.assertEqual(len(batch_res["results"]), 0)


if __name__ == "__main__":
    unittest.main()

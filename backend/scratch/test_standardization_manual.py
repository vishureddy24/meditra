"""
Manual Test Script for Workflow 3: Medical Standardization Agent.

Tests real live external APIs:
  - Disease: "type 2 diabetes mellitus" -> ICD-11 (WHO API)
  - Medicine: "aspirin"                 -> RxNorm (NLM API)
  - Lab Test: "glucose"                 -> LOINC (LOINC API)
"""

import os
import sys
from pathlib import Path

# Ensure backend directory is in sys.path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from dotenv import load_dotenv
load_dotenv(backend_dir / ".env")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from app.services.standardization_service import standardize_single_entity, standardize_batch_entities


def run_manual_test():
    print("======================================================================")
    print("    WORKFLOW 3: MEDICAL STANDARDIZATION AGENT MANUAL TEST            ")
    print("======================================================================\n")

    test_cases = [
        ("DISEASE", "type 2 diabetes mellitus"),
        ("MEDICINE", "aspirin"),
        ("LAB_TEST", "glucose")
    ]

    for entity_type, text in test_cases:
        res = standardize_single_entity(entity_type, text)
        std = res["standardization"]

        print(f"Source: {res['source_text']}")
        print(f"Type:   {res['entity_type']}")
        print(f"System: {std['system']}")
        print(f"Code:   {std['code'] or 'null'}")
        print(f"Display:{std['display'] or 'null'}")
        print(f"Status: {std['match_status']}")
        print("-" * 50)

    print("\n--- Testing Batch Standardization Payload ---")
    batch_input = [
        {"text": "type 2 diabetes mellitus", "confidence": 0.92, "entity_type": "DISEASE"},
        {"text": "essential hypertension", "confidence": 0.88, "entity_type": "DISEASE"},
        {"text": "aspirin", "confidence": 0.95, "entity_type": "MEDICINE"}
    ]
    batch_res = standardize_batch_entities(
        patient_id="P-TEST-101",
        patient_name="Validation Patient",
        report_id="R-TEST-101",
        entities=batch_input
    )
    print(f"Patient ID: {batch_res['patient_id']}")
    print(f"Report ID:  {batch_res['report_id']}")
    print(f"Total Processed Results: {len(batch_res['results'])}\n")
    print("======================================================================")


if __name__ == "__main__":
    run_manual_test()

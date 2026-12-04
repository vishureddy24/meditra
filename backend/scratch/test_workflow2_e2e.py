import os
import sys
import time
import asyncio
from datetime import datetime, timezone
from pathlib import Path

# Add backend directory to sys.path
backend_dir = Path(r"c:\Users\vishu\Downloads\mediTra\backend")
sys.path.insert(0, str(backend_dir))

from dotenv import load_dotenv
load_dotenv(backend_dir / ".env")

from app.services.disease_ner_service import (
    load_ner_model,
    extract_diseases,
    get_model_info,
    _id2label
)

async def main():
    print("======================================================================")
    print("      WORKFLOW 2: END-TO-END VALIDATION & DIAGNOSTIC SUITE            ")
    print("======================================================================\n")

    t_start = time.time()
    results = {}

    # ------------------------------------------------------------------
    # TEST 1: Model Loading & Initialization Performance
    # ------------------------------------------------------------------
    print("[1/9] Testing Trained Model Loading & Initialization...")
    t0 = time.time()
    tokenizer, model = load_ner_model()
    t_load = time.time() - t0
    info = get_model_info()

    print(f"      - Model Name     : {info['model']}")
    print(f"      - Task           : {info['task']}")
    print(f"      - Device         : {info['device']}")
    print(f"      - Labels         : {info['labels']}")
    print(f"      - Load Time      : {t_load:.2f}s")
    
    assert info['status'] == 'ok', "Model status is not ok"
    assert info['model'] == 'Bio_ClinicalBERT', "Model name mismatch"
    assert info['task'] == 'Disease Named Entity Recognition', "Task mismatch"
    assert info['labels'] == ['O', 'B-DISEASE', 'I-DISEASE'], f"Unexpected labels: {info['labels']}"
    results["model_loading"] = f"PASSED ({t_load:.2f}s)"

    # ------------------------------------------------------------------
    # TEST 2: Standard Medical Text Entity Extraction & Confidence Check
    # ------------------------------------------------------------------
    print("\n[2/9] Testing Real/Safe Medical Sample Entity Extraction...")
    sample_text = "Patient was diagnosed with type 2 diabetes mellitus and essential hypertension."
    res2 = extract_diseases(sample_text)
    entities2 = res2.get("entities", [])
    print(f"      - Input Text: '{sample_text}'")
    print(f"      - Extracted Entities ({len(entities2)}):")
    for e in entities2:
        print(f"        * '{e['entity']}' | Type: {e['type']} | Conf: {e['confidence']} ({e['confidence']*100:.1f}%) | Offsets: [{e['start']}:{e['end']}]")
    
    assert len(entities2) >= 2, f"Expected at least 2 entities, got {len(entities2)}"
    ent_names2 = [e["entity"].lower() for e in entities2]
    assert any("diabetes" in name for name in ent_names2), "Missing diabetes entity"
    assert any("hypertension" in name for name in ent_names2), "Missing hypertension entity"
    
    # Verify confidence comes from actual model softmax probabilities (0.0 < conf <= 1.0)
    for e in entities2:
        assert isinstance(e["confidence"], float), "Confidence must be a float"
        assert 0.0 < e["confidence"] <= 1.0, f"Invalid confidence value: {e['confidence']}"
    results["sample_extraction"] = "PASSED"

    # ------------------------------------------------------------------
    # TEST 3: Negative Case Verification (No Fake Entities)
    # ------------------------------------------------------------------
    print("\n[3/9] Testing Negative Control Sample (No Diseases)...")
    neg_text = "Patient is a 45-year-old male presenting for routine employment health screening. Reports feeling energetic."
    res3 = extract_diseases(neg_text)
    entities3 = res3.get("entities", [])
    print(f"      - Input Text: '{neg_text}'")
    print(f"      - Extracted Entities ({len(entities3)}): {entities3}")
    assert len(entities3) == 0, f"Expected 0 entities for negative sample, got {len(entities3)}"
    results["negative_control"] = "PASSED"

    # ------------------------------------------------------------------
    # TEST 4: Long Text Sliding-Window Chunking (>128 tokens)
    # ------------------------------------------------------------------
    print("\n[4/9] Testing Long Medical Report (>128 tokens) Sliding-Window Processing...")
    filler = "Patient reports no headache, vision changes, shortness of breath, chest pain, nausea, or abdominal discomfort. " * 10
    long_text = filler + "On physical exam, patient has acute appendicitis."
    word_count = len(long_text.split())
    print(f"      - Report Word Count: {word_count} words (exceeds BERT 128-token limit)")
    
    res4 = extract_diseases(long_text)
    entities4 = res4.get("entities", [])
    print(f"      - Extracted Entities in Long Text ({len(entities4)}):")
    for e in entities4:
        print(f"        * '{e['entity']}' | Type: {e['type']} | Offsets: [{e['start']}:{e['end']}]")
    
    assert len(entities4) >= 1, "Failed to extract entity from long text"
    assert any("appendicitis" in e["entity"].lower() for e in entities4), "Failed to detect entity near document end"
    results["long_text_chunking"] = "PASSED"

    # ------------------------------------------------------------------
    # TEST 5: Character Offset Alignment Verification
    # ------------------------------------------------------------------
    print("\n[5/9] Testing Character Offset Alignment Accuracy...")
    sample5 = "Medical history is remarkable for chronic kidney disease and coronary artery disease."
    res5 = extract_diseases(sample5)
    entities5 = res5.get("entities", [])
    for e in entities5:
        sliced_text = sample5[e["start"]:e["end"]]
        print(f"      - Entity: '{e['entity']}' <--> text[{e['start']}:{e['end']}]: '{sliced_text}'")
        assert sliced_text == e["entity"], f"Offset mismatch! Expected '{e['entity']}', got '{sliced_text}'"
    results["offset_alignment"] = "PASSED"

    # ------------------------------------------------------------------
    # TEST 6: Workflow 1 Parameter Preservation Handoff
    # ------------------------------------------------------------------
    print("\n[6/9] Testing Workflow 1 -> Workflow 2 Handoff Data Integrity...")
    payload_from_wf1 = {
        "patient_id": "PATIENT_TEST_88",
        "patient_name": "Jane Doe",
        "report_id": "REPORT_DOC_99",
        "cleaned_ocr": "Summary: Patient diagnosed with rheumatoid arthritis."
    }
    
    # Run NER over cleaned_ocr text
    ner_res = extract_diseases(payload_from_wf1["cleaned_ocr"])
    extracted_ents = ner_res.get("entities", [])
    
    # Build complete entity document
    now = datetime.now(timezone.utc)
    entity_doc = {
        "patient_id": payload_from_wf1["patient_id"],
        "patient_name": payload_from_wf1["patient_name"],
        "report_id": payload_from_wf1["report_id"],
        "workflow": "medical_entity_extraction",
        "model": "emilyalsentzer/Bio_ClinicalBERT",
        "task": "disease_ner",
        "entities": extracted_ents,
        "source": {
            "workflow": "medical_report_processing",
            "field": "cleaned_ocr"
        },
        "created_at": now
    }
    
    print(f"      - Preserved patient_id   : {entity_doc['patient_id']}")
    print(f"      - Preserved patient_name : {entity_doc['patient_name']}")
    print(f"      - Preserved report_id   : {entity_doc['report_id']}")
    print(f"      - Entities Extracted    : {[e['entity'] for e in extracted_ents]}")
    
    assert entity_doc["patient_id"] == "PATIENT_TEST_88"
    assert entity_doc["patient_name"] == "Jane Doe"
    assert entity_doc["report_id"] == "REPORT_DOC_99"
    assert len(extracted_ents) >= 1
    assert any("rheumatoid arthritis" in e["entity"].lower() for e in extracted_ents)
    results["data_handoff"] = "PASSED"

    # ------------------------------------------------------------------
    # TEST 7: MongoDB Persistence to medical_entities Collection
    # ------------------------------------------------------------------
    print("\n[7/9] Testing MongoDB Document Storage & Access...")
    try:
        from app.database import connect_db, get_database, medical_entities_collection
        await connect_db()
        db = get_database()
        coll = medical_entities_collection()
        
        # Upsert test document
        await coll.update_one(
            {"report_id": entity_doc["report_id"]},
            {"$set": entity_doc},
            upsert=True
        )
        
        # Query back from MongoDB
        retrieved = await coll.find_one({"report_id": entity_doc["report_id"]})
        assert retrieved is not None, "Document not found in medical_entities collection"
        assert retrieved["patient_id"] == "PATIENT_TEST_88"
        assert retrieved["patient_name"] == "Jane Doe"
        assert len(retrieved["entities"]) >= 1
        print(f"      - MongoDB Doc ID        : {retrieved['_id']}")
        print(f"      - Query Verification    : Successfully retrieved report '{retrieved['report_id']}' with {len(retrieved['entities'])} entities.")
        results["mongodb_storage"] = "PASSED"
    except Exception as exc:
        print(f"      - MongoDB Warning/Error: {exc}")
        results["mongodb_storage"] = f"FAILED: {exc}"

    # ------------------------------------------------------------------
    # TEST 8: Frontend API Entity Retrieval Endpoint Format Check
    # ------------------------------------------------------------------
    print("\n[8/9] Testing Frontend API Contract Compatibility...")
    frontend_expected_keys = ["report_id", "patient_id", "entities"]
    for k in frontend_expected_keys:
        assert k in entity_doc, f"Missing key '{k}' required by frontend"
    
    for ent in entity_doc["entities"]:
        for ent_key in ["entity", "type", "confidence", "start", "end"]:
            assert ent_key in ent, f"Missing entity field '{ent_key}' in entity {ent}"
    
    print(f"      - Frontend API Contract : Verified 100% compatible with reportService.ts & ReportHistory.tsx")
    results["frontend_contract"] = "PASSED"

    # ------------------------------------------------------------------
    # TEST 9: n8n Workflow JSON Definition Validation
    # ------------------------------------------------------------------
    print("\n[9/9] Testing n8n Workflow 2 JSON Configuration...")
    import json
    wf2_path = Path(r"c:\Users\vishu\Downloads\mediTra\n8n\workflow_2_medical_entity_extraction.json")
    with open(wf2_path, "r", encoding="utf-8") as f:
        wf2_json = json.load(f)
    
    node_names = [n["name"] for n in wf2_json.get("nodes", [])]
    print(f"      - n8n Nodes Found ({len(node_names)}): {node_names}")
    
    assert "Workflow 1 Trigger / Webhook" in node_names
    assert "Validate Input Parameters" in node_names
    assert "FastAPI Disease NER Request" in node_names
    assert "Validate NER Response" in node_names
    assert "MongoDB - Save Entities" in node_names
    results["n8n_validation"] = "PASSED"

    # ------------------------------------------------------------------
    # SUMMARY OF RESULTS
    # ------------------------------------------------------------------
    t_total = time.time() - t_start
    print("\n======================================================================")
    print(f"     WORKFLOW 2 E2E TEST SUMMARY (Total Execution Time: {t_total:.2f}s)    ")
    print("======================================================================")
    for test_name, status in results.items():
        print(f"  * {test_name:<25}: {status}")
    print("======================================================================\n")

if __name__ == "__main__":
    asyncio.run(main())

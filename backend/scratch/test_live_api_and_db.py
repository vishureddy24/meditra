import sys
sys.path.insert(0, 'backend')
import json
import time
import urllib.request
import asyncio
from app.config import get_settings
from app.database import connect_db, close_db, standardized_medical_entities_collection

# 1. Test POST /api/v1/standardization over live HTTP
test_patient_id = "PAT-TEST-W3-001"
test_report_id = "REP-TEST-W3-900"
test_payload = {
    "patient_id": test_patient_id,
    "patient_name": "Integration Test Subject",
    "report_id": test_report_id,
    "entities": [
        {"text": "Type 2 diabetes mellitus", "entity_type": "DISEASE", "confidence": 0.98},
        {"text": "Metformin 500 MG Oral Tablet", "entity_type": "MEDICINE", "confidence": 0.95},
        {"text": "Glucose [Mass/volume] in Blood", "entity_type": "LAB_TEST", "confidence": 0.92},
        {"text": "nonexistent_gibberish_condition_xyz", "entity_type": "DISEASE", "confidence": 0.70}
    ]
}

req = urllib.request.Request(
    "http://127.0.0.1:8080/api/v1/standardization",
    data=json.dumps(test_payload).encode("utf-8"),
    headers={"Content-Type": "application/json", "Accept": "application/json"}
)

print("Calling POST http://127.0.0.1:8080/api/v1/standardization...")
with urllib.request.urlopen(req, timeout=30) as resp:
    status_code = resp.status
    response_data = json.loads(resp.read().decode("utf-8"))

print(f"HTTP Status: {status_code}")
print(f"Patient ID: {response_data.get('patient_id')}")
print(f"Report ID: {response_data.get('report_id')}")
print(f"Results Count: {len(response_data.get('results', []))}")

for idx, r in enumerate(response_data.get("results", [])):
    std = r.get("standardization", {})
    print(f"[{idx+1}] {r.get('entity_type')} '{r.get('source_text')}':")
    print(f"     System: {std.get('system')}, Code: {std.get('code')}, Match Status: {std.get('match_status')}")
    print(f"     Display: {std.get('display')}")

# Wait a moment for background task to complete MongoDB persistence
time.sleep(2)

# 2. Verify MongoDB Persistence
async def verify_mongo():
    print("\nVerifying MongoDB collection 'standardized_medical_entities'...")
    await connect_db()
    coll = standardized_medical_entities_collection()
    cursor = coll.find({"report_id": test_report_id})
    docs = await cursor.to_list(length=100)
    print(f"Found {len(docs)} documents saved to MongoDB for report_id '{test_report_id}':")
    for d in docs:
        term = d.get("terminology", {})
        print(f"  - Entity: {d.get('source_text')} ({d.get('entity_type')}) -> {term.get('system')} {term.get('code')} ({term.get('display')}) [Status: {d.get('match_status')}]")
    await close_db()

asyncio.run(verify_mongo())

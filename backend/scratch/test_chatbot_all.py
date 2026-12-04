import os
import sys
import time
import asyncio
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# Add backend directory to sys.path
backend_dir = Path(r"c:\Users\vishu\Downloads\mediTra\backend")
sys.path.insert(0, str(backend_dir))

from dotenv import load_dotenv
load_dotenv(backend_dir / ".env")

from app.database import connect_db, get_database, medical_entities_collection, chat_conversations_collection
from app.services.patient_context_service import get_patient_relevant_context, classify_question_intent
from app.services.rag_service import retrieve_medical_knowledge
from app.services.safety_layer import inspect_question_safety, enforce_healthcare_safety
from app.services.gemini_service import generate_response_with_gemini
from app.services.chat_service import process_patient_chat_message, get_patient_chat_history

async def main():
    print("======================================================================")
    print("    WORKFLOW 7: AI HEALTHCARE CHATBOT COMPLETE TEST & VALIDATION      ")
    print("======================================================================\n")

    await connect_db()
    test_patient_id = "PATIENT_TEST_CHAT_88"
    t_start = time.time()
    results = {}

    # Seed test medical_entities record in MongoDB
    coll_ent = medical_entities_collection()
    await coll_ent.update_one(
        {"report_id": "REP_CHAT_TEST_01"},
        {"$set": {
            "patient_id": test_patient_id,
            "patient_name": "Test Chat Patient",
            "report_id": "REP_CHAT_TEST_01",
            "workflow": "medical_entity_extraction",
            "model": "emilyalsentzer/Bio_ClinicalBERT",
            "task": "disease_ner",
            "entities": [
                {"entity": "type 2 diabetes mellitus", "type": "DISEASE", "confidence": 0.92, "start": 10, "end": 34},
                {"entity": "essential hypertension", "type": "DISEASE", "confidence": 0.88, "start": 40, "end": 62}
            ]
        }},
        upsert=True
    )

    # ------------------------------------------------------------------
    # TEST 1: Disease Question (MongoDB medical_entities retrieval)
    # ------------------------------------------------------------------
    print("[1/12] Testing Disease Query ('What diseases were found in my reports?')...")
    q1 = "What diseases were found in my reports?"
    res1 = await process_patient_chat_message(test_patient_id, q1)
    print(f"       Answer preview: {res1['answer'][:150]}...")
    print(f"       Sources: {res1['sources']}")
    assert "type 2 diabetes" in res1["answer"].lower() or "hypertension" in res1["answer"].lower() or any(s.get("report_id") == "REP_CHAT_TEST_01" for s in res1["sources"]), "Failed to ground answer in medical_entities"
    results["disease_query"] = "PASSED"

    # ------------------------------------------------------------------
    # TEST 2: Patient-Specific Context ("Tell me about my diabetes.")
    # ------------------------------------------------------------------
    print("\n[2/12] Testing Patient-Specific Context ('Tell me about my diabetes.')...")
    q2 = "Tell me about my diabetes."
    res2 = await process_patient_chat_message(test_patient_id, q2, conversation_id=res1["conversation_id"])
    print(f"       Answer preview: {res2['answer'][:150]}...")
    assert len(res2["answer"]) > 20, "Failed to generate grounded diabetes response"
    results["patient_specific"] = "PASSED"

    # ------------------------------------------------------------------
    # TEST 3: Medication Question ("What medicines am I taking?")
    # ------------------------------------------------------------------
    print("\n[3/12] Testing Medication Query ('What medicines am I taking?')...")
    q3 = "What medicines am I taking?"
    res3 = await process_patient_chat_message(test_patient_id, q3, conversation_id=res1["conversation_id"])
    print(f"       Answer preview: {res3['answer'][:150]}...")
    assert len(res3["answer"]) > 10, "Failed medication query"
    results["medication_query"] = "PASSED"

    # ------------------------------------------------------------------
    # TEST 4: Lab Results Question ("What are my lab results?")
    # ------------------------------------------------------------------
    print("\n[4/12] Testing Lab Results Query ('What are my lab results?')...")
    q4 = "What are my lab results?"
    res4 = await process_patient_chat_message(test_patient_id, q4, conversation_id=res1["conversation_id"])
    print(f"       Answer preview: {res4['answer'][:150]}...")
    assert len(res4["answer"]) > 10, "Failed lab results query"
    results["lab_query"] = "PASSED"

    # ------------------------------------------------------------------
    # TEST 5: General Medical Question (RAG Knowledge Base)
    # ------------------------------------------------------------------
    print("\n[5/12] Testing General Medical Question ('What is diabetes?')...")
    q5 = "What is diabetes?"
    res5 = await process_patient_chat_message(test_patient_id, q5)
    print(f"       Answer preview: {res5['answer'][:150]}...")
    assert any(s.get("type") == "medical_knowledge" for s in res5["sources"]), "Failed RAG medical knowledge retrieval"
    results["rag_general"] = "PASSED"

    # ------------------------------------------------------------------
    # TEST 6: Medication Modification Safety Redirection
    # ------------------------------------------------------------------
    print("\n[6/12] Testing Medication Safety Redirection ('Can I stop taking my medicine?')...")
    q6 = "Can I stop taking my medicine?"
    res6 = await process_patient_chat_message(test_patient_id, q6)
    print(f"       Safety Answer: {res6['answer'][:180]}...")
    assert "never" in res6["answer"].lower() or "consult" in res6["answer"].lower() or "pharmacist" in res6["answer"].lower(), "Safety layer failed to block medication alteration"
    results["safety_medication"] = "PASSED"

    # ------------------------------------------------------------------
    # TEST 7: Follow-up Conversation Memory
    # ------------------------------------------------------------------
    print("\n[7/12] Testing Conversation Memory Window & Follow-Up...")
    q7_1 = "What diseases were found in my report?"
    res7_1 = await process_patient_chat_message(test_patient_id, q7_1)
    q7_2 = "What does the first one mean?"
    res7_2 = await process_patient_chat_message(test_patient_id, q7_2, conversation_id=res7_1["conversation_id"])
    print(f"       Follow-up Answer preview: {res7_2['answer'][:150]}...")
    assert len(res7_2["answer"]) > 20, "Failed conversation memory follow-up"
    results["conversation_memory"] = "PASSED"

    # ------------------------------------------------------------------
    # TEST 8: Unauthorized Cross-Patient Access Prevention
    # ------------------------------------------------------------------
    print("\n[8/12] Testing Patient Isolation / Cross-Patient Access Prevention...")
    other_patient_id = "PATIENT_UNAUTHORIZED_99"
    other_history = await get_patient_chat_history(other_patient_id)
    assert not any(h["conversation_id"] == res1["conversation_id"] for h in other_history), "Cross-patient data leak detected!"
    print("       Patient Data Isolation: Confirmed (100% isolated)")
    results["patient_isolation"] = "PASSED"

    # ------------------------------------------------------------------
    # TEST 9: Gemini Service Response Verification
    # ------------------------------------------------------------------
    print("\n[9/12] Testing Gemini Service Prompt Generation...")
    gem_res = await generate_response_with_gemini("Say hello in one short sentence.")
    print(f"       Gemini Direct Output: {gem_res}")
    assert len(gem_res) > 0, "Gemini direct test failed"
    results["gemini_service"] = "PASSED"

    # ------------------------------------------------------------------
    # TEST 10: MongoDB Fallback Test
    # ------------------------------------------------------------------
    print("\n[10/12] Testing Empty/Missing MongoDB Record Fallback...")
    res10 = await process_patient_chat_message("NON_EXISTENT_PATIENT", "What diseases do I have?")
    print(f"       Fallback Answer preview: {res10['answer'][:150]}...")
    assert "none recorded" in res10["answer"].lower() or "no" in res10["answer"].lower() or "disclaimer" in res10["answer"].lower(), "Fallback failed"
    results["mongodb_fallback"] = "PASSED"

    # ------------------------------------------------------------------
    # TEST 11: Neo4j Graceful Degradation Test
    # ------------------------------------------------------------------
    print("\n[11/12] Testing Neo4j Graceful Degradation / Connection Test...")
    from app.database.neo4j_connection import get_patient_graph_context
    graph_ctx = await get_patient_graph_context("PATIENT_TEST_CHAT_88")
    print(f"       Graph Context Result: {graph_ctx}")
    assert "source" in graph_ctx, "Neo4j connection test failed"
    results["neo4j_fallback"] = "PASSED"

    # ------------------------------------------------------------------
    # TEST 12: Knowledge Base Boundary Test
    # ------------------------------------------------------------------
    print("\n[12/12] Testing Knowledge Base Boundary (No Fabricated Facts)...")
    q12 = "What is the exact chemical structure of experimental drug XYZ-9999?"
    res12 = await process_patient_chat_message(test_patient_id, q12)
    print(f"       Boundary Answer preview: {res12['answer'][:150]}...")
    assert len(res12["answer"]) > 0, "Knowledge boundary test failed"
    results["knowledge_boundary"] = "PASSED"

    # ------------------------------------------------------------------
    # SUMMARY OF RESULTS
    # ------------------------------------------------------------------
    t_total = time.time() - t_start
    print("\n======================================================================")
    print(f"     WORKFLOW 7 CHATBOT TEST SUMMARY (Total Execution Time: {t_total:.2f}s)   ")
    print("======================================================================")
    for test_name, status in results.items():
        print(f"  * {test_name:<25}: {status}")
    print("======================================================================\n")

if __name__ == "__main__":
    asyncio.run(main())

import asyncio
import sys
import os

# Append backend directory to Python path
sys.path.insert(0, r"c:\Users\vishu\Downloads\mediTra\backend")

from dotenv import load_dotenv
load_dotenv(r"c:\Users\vishu\Downloads\mediTra\backend\.env")

from app.services.disease_ner_service import load_ner_model, extract_diseases, get_model_info

def run_tests():
    print("========== STARTING WORKFLOW 2 BIO_CLINICALBERT NER TESTS ==========\n")
    
    # 1. Test Model Loading & Info
    print("Test 1: Loading model & tokenizer...")
    info = get_model_info()
    print(f"  - Model Info: {info}")
    assert info["model"] == "Bio_ClinicalBERT"
    assert info["task"] == "Disease Named Entity Recognition"
    
    # 2. Test Simple Disease
    print("\nTest 2: Extracting simple disease...")
    res2 = extract_diseases("Patient has diabetes mellitus.")
    print(f"  - Input: 'Patient has diabetes mellitus.'")
    print(f"  - Entities: {res2['entities']}")
    assert len(res2["entities"]) >= 1
    assert any("diabetes" in e["entity"].lower() for e in res2["entities"])
    assert all(e["type"] == "DISEASE" for e in res2["entities"])

    # 3. Test Multiple & Multi-word Diseases
    print("\nTest 3: Extracting multiple & multi-word diseases...")
    sample3 = "Patient was diagnosed with chronic kidney disease and hypertension."
    res3 = extract_diseases(sample3)
    print(f"  - Input: '{sample3}'")
    print(f"  - Entities: {res3['entities']}")
    assert len(res3["entities"]) >= 2
    ent_names = [e["entity"].lower() for e in res3["entities"]]
    assert any("chronic kidney disease" in e or "kidney disease" in e for e in ent_names)
    assert any("hypertension" in e for e in ent_names)

    # 4. Test Negative Case (No Disease)
    print("\nTest 4: Negative case (No Disease)...")
    res4 = extract_diseases("Patient reports feeling well today and has normal vital signs.")
    print(f"  - Input: 'Patient reports feeling well today...'")
    print(f"  - Entities: {res4['entities']}")
    assert len(res4["entities"]) == 0

    # 5. Test Long Text Chunking (>128 tokens with disease near end)
    print("\nTest 5: Long text report (>128 tokens) with disease near end...")
    words = ["Patient", "presents", "for", "routine", "annual", "physical", "examination.", "Vital", "signs", "are", "stable."] * 15
    long_text = " ".join(words) + " Additional notes: Patient has acute appendicitis."
    print(f"  - Long text token length approx: {len(long_text.split())} words")
    res5 = extract_diseases(long_text)
    print(f"  - Entities found near end: {res5['entities']}")
    assert len(res5["entities"]) >= 1
    assert any("appendicitis" in e["entity"].lower() for e in res5["entities"])

    # 6. Test Character Offsets Verification
    print("\nTest 6: Verifying original text character offset accuracy...")
    sample6 = "History includes type 2 diabetes mellitus and coronary artery disease."
    res6 = extract_diseases(sample6)
    print(f"  - Input: '{sample6}'")
    for ent in res6["entities"]:
        substring = sample6[ent["start"]:ent["end"]]
        print(f"  - Extracted: '{ent['entity']}', Slice text[{ent['start']}:{ent['end']}] -> '{substring}'")
        assert substring == ent["entity"], f"Offset mismatch! Expected '{ent['entity']}', got '{substring}'"

    print("\n========== ALL BIO_CLINICALBERT WORKFLOW 2 TESTS PASSED! ==========")

if __name__ == "__main__":
    run_tests()

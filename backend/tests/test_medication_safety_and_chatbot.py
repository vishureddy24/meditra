"""
Automated Test Suite for MediTra AI Medication Safety Intelligence and Chatbot Integration.

Tests:
  1. Drug-Drug Interactions (DDI) Canonical Retrieval & Auxiliary NLP Mechanism Classification
  2. Multi-ingredient Combination Product Decomposition (Augmentin, Percocet, Bactrim)
  3. Ambiguous and Unverified Drug Entity Diagnostics (Calcium, Vitamin D, FakeDrugXYZ)
  4. Pharmaceutical Salt and Dosage Stripping (Amlodipine besylate, Quetiapine fumarate, etc.)
  5. Drug-Food Interactions (DFI) Dietary Precaution Filtering & Unlisted Food Safety Guards
  6. Drug-Disease Clinical Evidence (CTD Curated Therapeutic vs. Marker vs. Inferred)
  7. FastAPI Endpoints (/api/v1/medication-safety/*)
  8. Chatbot Question Intent Classification, Grounding, & Context Injection
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.medication_safety import get_safety_engine
from app.services.medication_safety.normalization import (
    normalize_drug_name,
    normalize_disease_name,
    extract_entities_from_query,
    get_entity_match_info
)
from app.services.patient_context_service import classify_question_intent
from app.services.chat_service import _build_gemini_prompt


@pytest.fixture(scope="module")
def client():
    """TestClient fixture for FastAPI application."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def engine():
    """MedicationSafetyEngine fixture."""
    return get_safety_engine()


# ─── 1. Entity Normalization Tests ──────────────────────────────────────────

def test_drug_normalization_brand_and_dosages():
    # Brand to generic
    assert normalize_drug_name("Aspirin") == "acetylsalicylic acid"
    assert normalize_drug_name("Tylenol") == "acetaminophen"
    assert normalize_drug_name("Lipitor") == "atorvastatin"
    assert normalize_drug_name("Plavix") == "clopidogrel"
    assert normalize_drug_name("Coumadin") == "warfarin"

    # Dosage stripping
    assert normalize_drug_name("Metformin 500mg") == "metformin"
    assert normalize_drug_name("Ibuprofen 400 mg oral tablet") == "ibuprofen"
    assert normalize_drug_name("Atorvastatin calcium 20mg") == "atorvastatin"
    assert normalize_drug_name("Insulin 100 units/ml") == "insulin"


def test_drug_normalization_salts_and_formulations():
    # Salts
    assert normalize_drug_name("Amlodipine besylate") == "amlodipine"
    assert normalize_drug_name("Quetiapine fumarate") == "quetiapine"
    assert normalize_drug_name("Sildenafil citrate") == "sildenafil"
    assert normalize_drug_name("Metoprolol succinate") == "metoprolol"
    assert normalize_drug_name("Metoprolol tartrate") == "metoprolol"

    # Formulations
    assert normalize_drug_name("Metoprolol ER") == "metoprolol"
    assert normalize_drug_name("Wellbutrin XL") == "bupropion"


def test_combination_products_and_ambiguous_entities():
    # Multi-ingredient combination products
    info_aug = get_entity_match_info("Augmentin")
    assert info_aug.is_combination is True
    assert "amoxicillin" in info_aug.constituents
    assert "clavulanic acid" in info_aug.constituents
    assert info_aug.resolution_status == "combination"

    info_per = get_entity_match_info("Percocet")
    assert info_per.is_combination is True
    assert "oxycodone" in info_per.constituents
    assert "acetaminophen" in info_per.constituents

    info_bac = get_entity_match_info("Bactrim")
    assert info_bac.is_combination is True
    assert "sulfamethoxazole" in info_bac.constituents
    assert "trimethoprim" in info_bac.constituents

    # Ambiguous entities
    info_cal = get_entity_match_info("Calcium")
    assert info_cal.resolution_status == "ambiguous"
    assert info_cal.ambiguity_reason is not None

    info_vit = get_entity_match_info("Vitamin D")
    assert info_vit.resolution_status == "ambiguous"

    # Unverified / Unrecognized entity
    info_fake = get_entity_match_info("FakeDrugXYZ999")
    assert info_fake.resolution_status == "unverified"


def test_disease_normalization_abbreviations():
    assert normalize_disease_name("T2D") == "diabetes mellitus, type 2"
    assert normalize_disease_name("HTN") == "hypertension"
    assert normalize_disease_name("CKD") == "kidney diseases"
    assert normalize_disease_name("Acid Reflux") == "gastroesophageal reflux disease"


def test_extract_entities_from_query():
    text = "Can I take Aspirin with Warfarin if I have diabetes and drink alcohol?"
    extracted = extract_entities_from_query(text)
    assert "aspirin" in extracted["drugs"]
    assert "warfarin" in extracted["drugs"]
    assert "alcohol" in extracted["foods"]
    assert "diabetes" in extracted["conditions"]


# ─── 2. Drug-Drug Interaction (DDI) Tests ────────────────────────────────────

def test_ddi_known_interaction_pair(engine):
    # Aspirin + Warfarin
    res = engine.check_ddi("Aspirin", "Warfarin")
    assert res.interaction_detected is True
    assert res.match_status == "known_interaction"
    assert "anticoagulant" in (res.description or "").lower() or res.mechanism_category is not None


def test_ddi_canonical_symmetry(engine):
    # Order should not matter
    res_ab = engine.check_ddi("Clopidogrel", "Omeprazole")
    res_ba = engine.check_ddi("Omeprazole", "Clopidogrel")
    assert res_ab.interaction_detected is True
    assert res_ba.interaction_detected is True
    assert res_ab.description == res_ba.description
    assert res_ab.mechanism_category == res_ba.mechanism_category


def test_ddi_combination_medicine(engine):
    # Percocet contains oxycodone + acetaminophen. Check against Warfarin.
    res = engine.check_ddi("Percocet", "Warfarin")
    assert res.interaction_detected is True
    assert res.match_status == "known_interaction"
    assert res.drug_a.is_combination is True
    assert len(res.drug_a.constituents) == 2


def test_ddi_ambiguous_entity_guard(engine):
    res = engine.check_ddi("Calcium", "Ciprofloxacin")
    assert res.interaction_detected is False
    assert res.match_status == "ambiguous_entity"
    assert "ambiguous" in res.safety_guidance.lower()


def test_ddi_unverified_entity_guard(engine):
    res = engine.check_ddi("Metformin", "ImaginaryCompoundXYZ999")
    assert res.interaction_detected is False
    assert res.match_status == "ambiguous_entity"
    assert "unverified" in res.safety_guidance.lower() or "not found" in res.uncertainty_note.lower()


def test_ddi_known_non_interacting_pair(engine):
    # Both are verified canonical drugs in DrugBank with no documented pair
    res = engine.check_ddi("abacavir", "abemaciclib")
    assert res.interaction_detected is False
    assert res.match_status == "no_matching_record"
    assert "absence of evidence" in res.safety_guidance.lower()


def test_ddi_self_comparison_guard(engine):
    res = engine.check_ddi("Aspirin", "Aspirin")
    assert res.interaction_detected is False
    assert res.match_status == "ambiguous_entity"
    assert "duplicate" in res.safety_guidance.lower() or "same" in res.safety_guidance.lower()


# ─── 3. Drug-Food Interaction (DFI) Tests ────────────────────────────────────

def test_dfi_known_grapefruit_interaction(engine):
    res = engine.check_dfi("Atorvastatin", "grapefruit")
    assert res.interaction_detected is True
    assert res.match_status == "known_interaction"
    assert len(res.relevant_instructions) > 0
    assert any("grapefruit" in inst.instruction.lower() for inst in res.relevant_instructions)


def test_dfi_known_nutrient_interaction(engine):
    res = engine.check_dfi("Warfarin", "spinach")
    assert res.interaction_detected is True
    assert any("vitamin k" in inst.instruction.lower() for inst in res.relevant_instructions)


def test_dfi_general_dietary_guidance(engine):
    # When food is None, returns all food instructions for drug
    res = engine.check_dfi("Atorvastatin", None)
    assert res.interaction_detected is True
    assert len(res.instructions) >= 2


def test_dfi_combination_medicine(engine):
    # Percocet has acetaminophen (alcohol warning)
    res = engine.check_dfi("Percocet", "alcohol")
    assert res.interaction_detected is True
    assert res.drug.is_combination is True


def test_dfi_ambiguous_and_unverified(engine):
    res_amb = engine.check_dfi("Calcium", "grapefruit")
    assert res_amb.match_status == "ambiguous_entity"

    res_unv = engine.check_dfi("FakeDrugXYZ", "grapefruit")
    assert res_unv.match_status == "ambiguous_entity"


def test_dfi_unlisted_food(engine):
    res = engine.check_dfi("Atorvastatin", "watermelon")
    assert res.interaction_detected is False
    assert res.match_status == "no_matching_record"
    assert "watermelon" in res.safety_guidance.lower()
    assert "never" in res.safety_guidance.lower() or "not imply safety" in res.uncertainty_note.lower()


# ─── 4. Drug-Disease Clinical Evidence (CTD) Tests ───────────────────────────

def test_drug_disease_therapeutic_indication(engine):
    res = engine.check_drug_disease("Metformin", "Diabetes Mellitus, Type 2")
    assert res.association_found is True
    assert res.is_therapeutic_indication is True
    assert len(res.evidence_items) > 0
    assert "therapeutic" in res.clinical_interpretation.lower()


def test_drug_disease_mechanistic_association(engine):
    res = engine.check_drug_disease("Metformin", "Acidosis, Lactic")
    assert res.association_found is True
    assert res.is_biomarker_or_mechanism is True
    assert "mechanistic" in res.clinical_interpretation.lower() or "marker" in res.clinical_interpretation.lower()


def test_drug_disease_inferred_not_contraindication(engine):
    res = engine.check_drug_disease("Metformin", "Breast Neoplasms")
    assert res.association_found is True
    # Inferred gene-network overlaps should NOT be labeled therapeutic or contraindication
    assert res.is_therapeutic_indication is False
    assert res.is_biomarker_or_mechanism is False
    assert "not an established clinical contraindication" in res.clinical_interpretation.lower()


def test_drug_disease_no_association(engine):
    res = engine.check_drug_disease("Metformin", "ImaginaryDisorderZZZ")
    assert res.association_found is False
    assert res.match_status == "no_matching_record"
    assert "absence of evidence" in res.safety_guidance.lower()


# ─── 5. Comprehensive Safety Screening Tests ────────────────────────────────

def test_comprehensive_safety_check(engine):
    comp = engine.check_comprehensive_safety(
        medicines=["Aspirin", "Warfarin", "Atorvastatin"],
        conditions=["Type 2 Diabetes", "Hypertension"],
        foods=["Grapefruit", "Alcohol"]
    )
    assert comp.total_ddi_found >= 1
    assert comp.total_dfi_found >= 1
    assert comp.total_disease_evidence_found >= 1
    assert len(comp.ddi_results) == 3
    assert comp.overall_safety_disclaimer is not None


# ─── 6. FastAPI Endpoint Tests ───────────────────────────────────────────────

def test_api_ddi_endpoint(client):
    response = client.post(
        "/api/v1/medication-safety/ddi",
        json={"drug_a": "Aspirin", "drug_b": "Ibuprofen"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["interaction_detected"] is True
    assert data["match_status"] == "known_interaction"
    assert "adverse effects" in data["description"].lower()


def test_api_dfi_endpoint(client):
    response = client.post(
        "/api/v1/medication-safety/dfi",
        json={"drug": "Warfarin", "food": "spinach"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["interaction_detected"] is True
    assert len(data["relevant_instructions"]) > 0


def test_api_drug_disease_endpoint(client):
    response = client.post(
        "/api/v1/medication-safety/drug-disease",
        json={"drug": "Metformin", "disease": "Diabetes Mellitus, Type 2"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["association_found"] is True
    assert data["is_therapeutic_indication"] is True


def test_api_comprehensive_check_endpoint(client):
    response = client.post(
        "/api/v1/medication-safety/check",
        json={
            "medicines": ["Clopidogrel", "Omeprazole"],
            "conditions": ["Coronary Artery Disease"],
            "foods": ["Alcohol"]
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["total_ddi_found"] >= 1
    assert "summary" in data


# ─── 7. Chatbot Integration & Prompt Grounding Tests ─────────────────────────

def test_chatbot_intent_classification():
    intent1 = classify_question_intent("Can I take aspirin with warfarin?")
    assert intent1["needs_medication_safety"] is True

    intent2 = classify_question_intent("Is grapefruit safe with atorvastatin?")
    assert intent2["needs_medication_safety"] is True

    intent3 = classify_question_intent("What is hemoglobin?")
    assert intent3["needs_medication_safety"] is False


def test_gemini_prompt_includes_medication_safety():
    mock_patient_context = {
        "patient_name": "John Doe",
        "diseases": [{"entity": "Type 2 Diabetes", "source": "medical_entities"}],
        "medicines": ["Metformin", "Atorvastatin"],
        "allergies": ["Penicillin"],
        "labs": [],
        "medication_safety": [
            {
                "type": "drug_food",
                "entities": "Atorvastatin + Grapefruit",
                "detected": True,
                "match_status": "known_interaction",
                "evidence_source": "DrugBank 6.0 Food Interactions Corpus",
                "finding": "Avoid grapefruit products. May increase risk of myopathy.",
                "guidance": "Do not consume grapefruit while taking atorvastatin.",
                "uncertainty": "Adherence to dietary guidance is advised."
            }
        ]
    }
    prompt = _build_gemini_prompt(
        message="Can I have grapefruit with my breakfast?",
        patient_context=mock_patient_context,
        rag_chunks=[],
        history_str=""
    )
    assert "=== MEDICATION SAFETY & INTERACTION EVIDENCE (DrugBank & CTD) ===" in prompt
    assert "Atorvastatin + Grapefruit" in prompt
    assert "Avoid grapefruit products" in prompt
    assert "Match Status: known_interaction" in prompt

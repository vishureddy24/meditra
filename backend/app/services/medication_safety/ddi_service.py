"""
Drug-Drug Interaction (DDI) Service for MediTra AI.
Integrates:
  1. Exact canonical pair retrieval from DrugBank (O(1) indexed lookup) as primary system of record
  2. Multi-ingredient combination medicine expansion (e.g., Augmentin, Percocet)
  3. Resolution of ambiguous and unverified entities with explicit clinical diagnostics
  4. Auxiliary TF-IDF + Logistic Regression Pharmacological Mechanism Classifier
  5. Patient-facing and clinical safety guidance formulation with uncertainty disclosure
"""

import os
import json
import logging
from pathlib import Path
from typing import Optional, Tuple, Dict, Any, List
import joblib

from app.services.medication_safety.schemas import DDIResult, EntityMatchInfo
from app.services.medication_safety.normalization import get_entity_match_info
from app.services.medication_safety.retrieval import lookup_ddi

logger = logging.getLogger(__name__)

# Model Artifact Paths
BASE_DIR = Path(__file__).resolve().parents[3]
MODEL_DIR = BASE_DIR / "models" / "medication_safety"
VECTORIZER_PATH = MODEL_DIR / "ddi_vectorizer.joblib"
CLASSIFIER_PATH = MODEL_DIR / "ddi_classifier.joblib"
LABEL_MAP_PATH = MODEL_DIR / "ddi_label_mapping.json"

_VECTORIZER = None
_CLASSIFIER = None
_LABEL_MAPPING = None
_MODEL_LOAD_FAILED = False


def load_ddi_model():
    """Lazily loads vectorizer and classifier models."""
    global _VECTORIZER, _CLASSIFIER, _LABEL_MAPPING, _MODEL_LOAD_FAILED
    if _VECTORIZER is not None and _CLASSIFIER is not None:
        return _VECTORIZER, _CLASSIFIER, _LABEL_MAPPING

    if _MODEL_LOAD_FAILED:
        return None, None, None

    try:
        if VECTORIZER_PATH.exists() and CLASSIFIER_PATH.exists() and LABEL_MAP_PATH.exists():
            _VECTORIZER = joblib.load(str(VECTORIZER_PATH))
            _CLASSIFIER = joblib.load(str(CLASSIFIER_PATH))
            with open(LABEL_MAP_PATH, "r", encoding="utf-8") as f:
                _LABEL_MAPPING = json.load(f)
            logger.info("[DDI Service] Auxiliary ML Classifier loaded successfully.")
            return _VECTORIZER, _CLASSIFIER, _LABEL_MAPPING
        else:
            logger.warning("[DDI Service] Model artifacts not found. Operating in retrieval-only mode.")
            _MODEL_LOAD_FAILED = True
            return None, None, None
    except Exception as exc:
        logger.error(f"[DDI Service] Error loading ML model: {exc}")
        _MODEL_LOAD_FAILED = True
        return None, None, None


def classify_interaction_text(description: str) -> Tuple[Optional[str], Optional[float]]:
    """Uses the trained ML model to categorize the phrasing of the interaction narrative."""
    vectorizer, classifier, label_map = load_ddi_model()
    if not vectorizer or not classifier or not label_map or not description:
        return None, None

    try:
        X = vectorizer.transform([description])
        pred_idx = classifier.predict(X)[0]
        probs = classifier.predict_proba(X)[0]
        confidence = float(probs[pred_idx])

        # Map index to string label via id_to_label or classes list
        id_to_label = label_map.get("id_to_label", {})
        predicted_label = id_to_label.get(str(int(pred_idx)))
        if not predicted_label and "classes" in label_map:
            classes = label_map["classes"]
            if 0 <= int(pred_idx) < len(classes):
                predicted_label = classes[int(pred_idx)]
        if not predicted_label:
            predicted_label = "other_interaction"
        return predicted_label, round(confidence, 4)
    except Exception as exc:
        logger.warning(f"[DDI Service] ML classification error: {exc}")
        return None, None


def format_mechanism_display(mech_key: Optional[str]) -> str:
    """Formats raw mechanism key into human-readable clinical mechanism."""
    mapping = {
        "increased_risk_adverse_effects": "Increased Risk of Adverse Effects / Toxicity",
        "increased_serum_concentration": "Increased Blood/Serum Concentration (Reduced Clearance)",
        "decreased_serum_concentration": "Decreased Blood/Serum Concentration (Subtherapeutic Risk)",
        "decreased_metabolism": "Decreased Hepatic/Enzymatic Metabolism",
        "increased_metabolism": "Increased Metabolism (Accelerated Breakdown)",
        "increased_pharmacodynamic_activity": "Synergistic Pharmacodynamic Augmentation",
        "decreased_efficacy_or_antagonism": "Antagonism or Reduced Clinical Efficacy",
        "other_interaction": "Documented Pharmacological Interaction"
    }
    return mapping.get(mech_key or "", "Documented Pharmacological Interaction")


def check_drug_drug_interaction(drug_a_raw: str, drug_b_raw: str) -> DDIResult:
    """
    Evaluates whether two medications have a documented interaction.
    """
    match_a = get_entity_match_info(drug_a_raw, "drug")
    match_b = get_entity_match_info(drug_b_raw, "drug")

    # Guard 1: Missing or blank inputs
    if not match_a.normalized_name or not match_b.normalized_name:
        return DDIResult(
            drug_a=match_a,
            drug_b=match_b,
            match_status="insufficient_evidence",
            interaction_detected=False,
            safety_guidance="Please provide two valid medication names to evaluate potential drug-drug interactions.",
            uncertainty_note="Unable to process empty or blank medication names."
        )

    # Guard 2: Ambiguous entities requiring clinical clarification
    if match_a.resolution_status == "ambiguous" or match_b.resolution_status == "ambiguous":
        ambig_info = match_a if match_a.resolution_status == "ambiguous" else match_b
        return DDIResult(
            drug_a=match_a,
            drug_b=match_b,
            match_status="ambiguous_entity",
            interaction_detected=False,
            safety_guidance=(
                f"**Ambiguous Medication Specified ({ambig_info.raw_name})**\n\n"
                f"{ambig_info.ambiguity_reason}\n\n"
                "Please specify the exact active medication to ensure accurate interaction screening."
            ),
            uncertainty_note=f"Cannot screen interaction for broad or ambiguous class '{ambig_info.raw_name}'."
        )

    # Guard 3: Unverified / Unrecognized entities
    if match_a.resolution_status == "unverified" or match_b.resolution_status == "unverified":
        unver_info = match_a if match_a.resolution_status == "unverified" else match_b
        return DDIResult(
            drug_a=match_a,
            drug_b=match_b,
            match_status="ambiguous_entity",
            interaction_detected=False,
            safety_guidance=(
                f"**Unverified Medication Name ({unver_info.raw_name})**\n\n"
                f"Could not confidently resolve '{unver_info.raw_name}' to a verified pharmaceutical entity in our DrugBank reference database. "
                "Please verify the medication spelling or provide the generic active ingredient."
            ),
            uncertainty_note=f"Unrecognized entity: '{unver_info.raw_name}' was not found in DrugBank reference knowledgebase. Lack of match does NOT imply safety."
        )

    # Guard 4: Self-comparison
    if match_a.normalized_name == match_b.normalized_name:
        return DDIResult(
            drug_a=match_a,
            drug_b=match_b,
            match_status="ambiguous_entity",
            interaction_detected=False,
            safety_guidance=(
                f"Both inputs refer to the same active medication ({match_a.normalized_name.title()}). "
                "Ensure you do not accidentally take duplicate dosages of the same drug. "
                "Confirm prescribed dosing instructions with your physician or pharmacist."
            ),
            uncertainty_note="Self-comparison: No drug-drug pair interaction possible for identical active ingredients."
        )

    # Multi-ingredient combination handling
    constituents_a = match_a.constituents if match_a.is_combination else [match_a.normalized_name]
    constituents_b = match_b.constituents if match_b.is_combination else [match_b.normalized_name]

    detected_interactions: List[Dict[str, Any]] = []

    for ca in constituents_a:
        for cb in constituents_b:
            if ca == cb:
                continue
            rec = lookup_ddi(ca, cb)
            if rec:
                detected_interactions.append({
                    "drug_a_sub": ca,
                    "drug_b_sub": cb,
                    "mechanism": rec["mechanism"],
                    "description": rec["description"]
                })

    if detected_interactions:
        primary = detected_interactions[0]
        primary_mech = primary["mechanism"]
        primary_desc = primary["description"]
        human_mech = format_mechanism_display(primary_mech)

        secondary_descs = [
            f"[{item['drug_a_sub'].title()} + {item['drug_b_sub'].title()}]: {item['description']}"
            for item in detected_interactions[1:]
        ]

        # Build comprehensive guidance
        if match_a.is_combination or match_b.is_combination:
            comb_details = "\n".join([f"- **{i['drug_a_sub'].title()} + {i['drug_b_sub'].title()}:** {i['description']}" for i in detected_interactions])
            safety_guidance = (
                f"**Combination Interaction Detected ({human_mech})**\n\n"
                f"One or more active constituents in **{match_a.raw_name}** and **{match_b.raw_name}** have documented interactions:\n\n"
                f"{comb_details}\n\n"
                f"**Clinical Recommendation:** Combining these medications presents documented interaction risks. "
                "Notify your prescribing doctor or pharmacist before taking them together. Do not alter or stop prescribed dosages without medical advice."
            )
        else:
            safety_guidance = (
                f"**Interaction Detected ({human_mech})**\n\n"
                f"**Clinical Finding:** {primary_desc}\n\n"
                f"**Recommendation:** Combining {match_a.raw_name} with {match_b.raw_name} "
                "carries a documented interaction risk. Please notify your prescribing doctor or pharmacist before "
                "taking these medications together. Do not alter doses or stop taking prescribed medication without clinical supervision."
            )

        # Classify phrasing with auxiliary ML model
        ml_mech, ml_conf = classify_interaction_text(primary_desc)

        return DDIResult(
            interaction_type="drug_drug",
            drug_a=match_a,
            drug_b=match_b,
            match_status="known_interaction",
            interaction_detected=True,
            mechanism_category=primary_mech,
            description=primary_desc,
            secondary_descriptions=secondary_descs,
            evidence_source="DrugBank 6.0 Knowledgebase (Curated Pharmacology)",
            model_name="Auxiliary NLP Mechanism Classifier (DrugBank Template Recognition)",
            model_confidence=ml_conf,
            safety_guidance=safety_guidance,
            uncertainty_note="Interaction retrieved from DrugBank 6.0 curated evidence. Confidence reflects NLP template recognition; patient-specific risk must be evaluated by a clinician."
        )
    else:
        # No documented interaction in dataset
        safety_guidance = (
            f"**No Documented Interaction Found in DrugBank**\n\n"
            f"There is no documented interaction between **{match_a.raw_name}** and **{match_b.raw_name}** "
            "in our DrugBank reference dataset.\n\n"
            "**Important Safety Notice:** Absence of evidence in this dataset does **NOT** guarantee clinical safety. "
            "Other factors such as renal/hepatic function, genetics, OTC supplements, or unindexed formulations "
            "may still affect safety. Always consult your prescribing doctor or pharmacist."
        )

        return DDIResult(
            interaction_type="drug_drug",
            drug_a=match_a,
            drug_b=match_b,
            match_status="no_matching_record",
            interaction_detected=False,
            mechanism_category=None,
            description=None,
            secondary_descriptions=[],
            evidence_source="DrugBank 6.0 Knowledgebase (Curated Pharmacology)",
            model_name="Auxiliary NLP Mechanism Classifier (DrugBank Template Recognition)",
            model_confidence=None,
            safety_guidance=safety_guidance,
            uncertainty_note="Absence of a record does not mean safe. Database coverage is limited to documented interactions."
        )

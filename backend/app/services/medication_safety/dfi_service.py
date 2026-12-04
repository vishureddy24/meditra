"""
Drug-Food Interaction (DFI) Service for MediTra AI.
Retrieves and filters dietary guidelines, alcohol warnings, and food interactions
from the DrugBank Food Interactions Corpus.
Supports multi-ingredient combinations, ambiguous entity diagnostics, and explicit uncertainty disclosure.
"""

import re
import logging
from typing import Optional, List, Dict, Any

from app.services.medication_safety.schemas import DFIResult, DFIFoodInstruction, EntityMatchInfo
from app.services.medication_safety.normalization import get_entity_match_info
from app.services.medication_safety.retrieval import lookup_dfi

logger = logging.getLogger(__name__)

# Map common food / beverage keywords to categories
FOOD_CATEGORY_KEYWORDS = {
    "grapefruit": ["grapefruit", "pomelo", "citrus"],
    "dairy_calcium": ["dairy", "milk", "cheese", "yogurt", "calcium", "ice cream"],
    "alcohol": ["alcohol", "beer", "wine", "ethanol", "liquor", "cocktail", "spirits"],
    "caffeine": ["caffeine", "coffee", "tea", "energy drink", "cola"],
    "herbs_supplements": ["herb", "supplement", "st. john", "ginkgo", "garlic", "ginger", "ginseng", "vitamin"],
    "potassium_salt": ["potassium", "salt substitute", "banana", "salt"],
    "tyramine": ["tyramine", "aged cheese", "cured meat", "fermented", "soy sauce"],
    "vitamin_k": ["vitamin k", "leafy green", "spinach", "kale", "broccoli", "collard"],
    "high_fat": ["high fat", "fatty meal", "high-fat", "greasy"],
    "food_general": ["food", "meal", "eating", "empty stomach", "water"]
}


def categorize_food_term(food_text: Optional[str]) -> List[str]:
    """Identifies dietary categories from a food term using word boundaries."""
    if not food_text:
        return []
    f_lower = food_text.lower().strip()
    matched_cats = []
    for cat, keywords in FOOD_CATEGORY_KEYWORDS.items():
        for k in keywords:
            if re.search(r"\b" + re.escape(k) + r"\b", f_lower):
                matched_cats.append(cat)
                break
    return matched_cats


def check_drug_food_interaction(drug_raw: str, food_raw: Optional[str] = None) -> DFIResult:
    """
    Evaluates whether a medication has documented food/beverage interactions or dietary precautions.
    """
    match_drug = get_entity_match_info(drug_raw, "drug")

    # Guard 1: Missing or blank input
    if not match_drug.normalized_name:
        return DFIResult(
            drug=match_drug,
            queried_food=food_raw,
            match_status="insufficient_evidence",
            interaction_detected=False,
            instructions=[],
            relevant_instructions=[],
            safety_guidance="Please provide a valid medication name to check food interactions.",
            uncertainty_note="Unable to process empty or blank medication name."
        )

    # Guard 2: Ambiguous medication name
    if match_drug.resolution_status == "ambiguous":
        return DFIResult(
            drug=match_drug,
            queried_food=food_raw,
            match_status="ambiguous_entity",
            interaction_detected=False,
            instructions=[],
            relevant_instructions=[],
            safety_guidance=(
                f"**Ambiguous Medication Specified ({match_drug.raw_name})**\n\n"
                f"{match_drug.ambiguity_reason}\n\n"
                "Please specify the exact active medication to check for dietary and food precautions."
            ),
            uncertainty_note=f"Cannot screen food interaction for ambiguous term '{match_drug.raw_name}'."
        )

    # Guard 3: Unverified medication name
    if match_drug.resolution_status == "unverified":
        return DFIResult(
            drug=match_drug,
            queried_food=food_raw,
            match_status="ambiguous_entity",
            interaction_detected=False,
            instructions=[],
            relevant_instructions=[],
            safety_guidance=(
                f"**Unverified Medication Name ({match_drug.raw_name})**\n\n"
                f"Could not confidently resolve '{match_drug.raw_name}' to a verified pharmaceutical entity in our DrugBank reference database. "
                "Please verify the medication spelling or provide the generic active ingredient."
            ),
            uncertainty_note=f"Unrecognized entity: '{match_drug.raw_name}' was not found in DrugBank reference knowledgebase. Lack of match does NOT imply safety."
        )

    # Database Retrieval: Support combination products by aggregating constituents
    constituents = match_drug.constituents if match_drug.is_combination else [match_drug.normalized_name]
    raw_instructions = []
    seen_instructions = set()

    for const in constituents:
        items = lookup_dfi(const)
        for it in items:
            inst_text = it["instruction"]
            if inst_text not in seen_instructions:
                seen_instructions.add(inst_text)
                raw_instructions.append(it)

    all_instructions: List[DFIFoodInstruction] = [
        DFIFoodInstruction(
            instruction=item["instruction"],
            categories=item["categories"],
            reference=item.get("reference")
        )
        for item in raw_instructions
    ]

    queried_food_clean = food_raw.strip() if food_raw else None

    if not all_instructions:
        # No records for this drug in DFI database
        safety_guidance = (
            f"**No Specific Food Restrictions Documented for {match_drug.raw_name}**\n\n"
            f"Our reference database contains no specific food or beverage precautions for **{match_drug.raw_name}**.\n\n"
            f"**Important Safety Notice:** Lack of documented food interactions in this dataset does **NOT** guarantee clinical safety. "
            "Unless advised otherwise by your doctor, take medications with a full glass of water. "
            "Always check the prescription label and consult your pharmacist for drug-specific dietary directions."
        )
        return DFIResult(
            drug=match_drug,
            queried_food=queried_food_clean,
            match_status="no_matching_record",
            interaction_detected=False,
            instructions=[],
            relevant_instructions=[],
            safety_guidance=safety_guidance,
            uncertainty_note="Absence of a record does not guarantee that no food interactions exist. Consult prescribing information."
        )

    # If food is specified, filter instructions
    if queried_food_clean:
        food_categories = categorize_food_term(queried_food_clean)
        food_lower = queried_food_clean.lower()

        relevant: List[DFIFoodInstruction] = []
        for inst in all_instructions:
            # Check category match (exclude food_general unless specifically querying about meal/food timing)
            specific_cats = [c for c in food_categories if c != "food_general"]
            has_cat_match = any(cat in inst.categories for cat in specific_cats)
            if "food_general" in food_categories and any(w in food_lower for w in ["food", "meal", "eating", "stomach", "water"]):
                if "food_general" in inst.categories:
                    has_cat_match = True

            # Check text keyword match using word boundaries
            has_text_match = bool(re.search(r"\b" + re.escape(food_lower) + r"\b", inst.instruction.lower()))
            if has_cat_match or has_text_match:
                relevant.append(inst)

        if relevant:
            inst_text = "\n\n".join([f"- **Caution:** {r.instruction}" for r in relevant])
            safety_guidance = (
                f"**Food Interaction Detected for {match_drug.raw_name} with '{queried_food_clean}'**\n\n"
                f"{inst_text}\n\n"
                f"**Clinical Recommendation:** Follow the above dietary restriction carefully to avoid reduced medication efficacy "
                f"or heightened adverse effects. Discuss dietary habits with your doctor or pharmacist."
            )
            return DFIResult(
                drug=match_drug,
                queried_food=queried_food_clean,
                match_status="known_interaction",
                interaction_detected=True,
                instructions=all_instructions,
                relevant_instructions=relevant,
                safety_guidance=safety_guidance,
                uncertainty_note="Interaction confirmed in DrugBank Food Interactions dataset. Adherence to dietary guidance is advised."
            )
        else:
            # Drug has other food instructions, but not for the specific queried food
            other_summaries = "\n".join([f"- {i.instruction}" for i in all_instructions[:3]])
            safety_guidance = (
                f"**No Specific Interaction Documented between {match_drug.raw_name} and '{queried_food_clean}'**\n\n"
                f"No specific restriction regarding '{queried_food_clean}' was found in the DrugBank reference dataset. "
                f"However, **{match_drug.raw_name}** has other documented dietary instructions:\n{other_summaries}\n\n"
                "**Crucial Clinical Notice:** An unlisted food must **NEVER** be automatically assumed safe. "
                "Unindexed or subtle dietary interactions may exist. Verify with your pharmacist to ensure this dietary choice is safe with your regimen."
            )
            return DFIResult(
                drug=match_drug,
                queried_food=queried_food_clean,
                match_status="no_matching_record",
                interaction_detected=False,
                instructions=all_instructions,
                relevant_instructions=[],
                safety_guidance=safety_guidance,
                uncertainty_note=f"No specific interaction found with '{queried_food_clean}'. Absence of record does not imply safety. General instructions for {match_drug.raw_name} remain applicable."
            )
    else:
        # No specific food queried: return all general dietary instructions
        inst_text = "\n\n".join([f"- {r.instruction}" for r in all_instructions])
        safety_guidance = (
            f"**Dietary & Food Guidance for {match_drug.raw_name}:**\n\n"
            f"{inst_text}\n\n"
            f"**Recommendation:** Adhere to these dietary instructions while taking this medication. "
            f"If in doubt, consult your prescribing physician."
        )
        return DFIResult(
            drug=match_drug,
            queried_food=None,
            match_status="known_interaction",
            interaction_detected=True,
            instructions=all_instructions,
            relevant_instructions=all_instructions,
            safety_guidance=safety_guidance,
            uncertainty_note="All documented dietary instructions returned from DrugBank Food Interactions database."
        )

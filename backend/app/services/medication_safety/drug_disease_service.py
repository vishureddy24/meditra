"""
Drug-Disease Safety & Evidence Retrieval Service for MediTra AI.
Interfaces with the Comparative Toxicogenomics Database (CTD) curated evidence:
  1. Therapeutic indications (direct curative/palliative clinical relationship)
  2. Marker/mechanism associations (biomarker, disease etiology, or mechanistic risk)
  3. High-confidence computational inferred associations (gene network overlap)
Adheres to clinical safety standards: inferred associations are never presented as established contraindications.
"""

import logging
from typing import List, Dict, Any, Optional

from app.services.medication_safety.schemas import (
    DrugDiseaseResult,
    CTDEvidenceItem,
    EntityMatchInfo
)
from app.services.medication_safety.normalization import get_entity_match_info
from app.services.medication_safety.retrieval import lookup_ctd_disease

logger = logging.getLogger(__name__)


def check_drug_disease_evidence(drug_raw: str, disease_raw: str) -> DrugDiseaseResult:
    """
    Evaluates whether a medication has documented clinical or mechanistic
    associations with a disease or condition in the CTD reference dataset.
    """
    match_drug = get_entity_match_info(drug_raw, "drug")
    match_disease = get_entity_match_info(disease_raw, "disease")

    # Guard 1: Missing or blank input
    if not match_drug.normalized_name or not match_disease.normalized_name:
        return DrugDiseaseResult(
            drug=match_drug,
            disease=match_disease,
            match_status="insufficient_evidence",
            association_found=False,
            is_therapeutic_indication=False,
            is_biomarker_or_mechanism=False,
            evidence_items=[],
            evidence_source="Comparative Toxicogenomics Database (CTD)",
            clinical_interpretation="Insufficient medication or condition name provided.",
            safety_guidance="Please provide both a valid medication name and a medical condition to evaluate safety evidence.",
            uncertainty_note="Unable to process empty or blank entity names."
        )

    # Guard 2: Ambiguous medication name
    if match_drug.resolution_status == "ambiguous":
        return DrugDiseaseResult(
            drug=match_drug,
            disease=match_disease,
            match_status="ambiguous_entity",
            association_found=False,
            is_therapeutic_indication=False,
            is_biomarker_or_mechanism=False,
            evidence_items=[],
            evidence_source="Comparative Toxicogenomics Database (CTD)",
            clinical_interpretation="Ambiguous medication name provided.",
            safety_guidance=(
                f"**Ambiguous Medication Specified ({match_drug.raw_name})**\n\n"
                f"{match_drug.ambiguity_reason}\n\n"
                "Please specify the exact active medication to evaluate drug-condition safety."
            ),
            uncertainty_note=f"Cannot screen condition safety for ambiguous term '{match_drug.raw_name}'."
        )

    # Guard 3: Unverified medication name
    if match_drug.resolution_status == "unverified":
        return DrugDiseaseResult(
            drug=match_drug,
            disease=match_disease,
            match_status="ambiguous_entity",
            association_found=False,
            is_therapeutic_indication=False,
            is_biomarker_or_mechanism=False,
            evidence_items=[],
            evidence_source="Comparative Toxicogenomics Database (CTD)",
            clinical_interpretation="Unverified medication name provided.",
            safety_guidance=(
                f"**Unverified Medication Name ({match_drug.raw_name})**\n\n"
                f"Could not confidently resolve '{match_drug.raw_name}' to a verified pharmaceutical entity in our reference database. "
                "Please verify the medication spelling or provide the generic active ingredient."
            ),
            uncertainty_note=f"Unrecognized entity: '{match_drug.raw_name}' was not found in reference knowledgebase. Lack of match does NOT imply safety."
        )

    # Database Retrieval: Support combination products and synonym lookups
    import re
    constituents = match_drug.constituents if match_drug.is_combination else [match_drug.normalized_name]
    clean_raw = re.sub(r'\b\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|tablet|capsule|oral)?\b', '', match_drug.raw_name, flags=re.IGNORECASE).strip().lower()
    raw_candidates = [match_drug.raw_name.lower().strip()]
    if clean_raw and clean_raw != match_drug.raw_name.lower().strip():
        raw_candidates.append(clean_raw)
    candidate_chemicals = list(dict.fromkeys(constituents + raw_candidates))
    rows = []
    seen_keys = set()

    for const in candidate_chemicals:
        sub_rows = lookup_ctd_disease(const, match_disease.normalized_name, limit=10)
        for r in sub_rows:
            key = (r["chemical_name"], r["disease_name"], r["direct_evidence"], r["inference_gene"])
            if key not in seen_keys:
                seen_keys.add(key)
                rows.append(r)

    evidence_items: List[CTDEvidenceItem] = []
    has_therapeutic = False
    has_marker_mechanism = False
    max_inference_score: float = 0.0

    for r in rows:
        direct = r.get("direct_evidence")
        if direct == "therapeutic":
            has_therapeutic = True
            ev_type = "therapeutic"
        elif direct == "marker/mechanism":
            has_marker_mechanism = True
            ev_type = "marker/mechanism"
        else:
            ev_type = "inferred_high_confidence"

        score = float(r.get("inference_score") or 0.0)
        if score > max_inference_score:
            max_inference_score = score

        evidence_items.append(
            CTDEvidenceItem(
                chemical_name=r.get("chemical_name", match_drug.raw_name),
                chemical_id=r.get("chemical_id"),
                disease_name=r.get("disease_name", match_disease.raw_name),
                disease_id=r.get("disease_id"),
                evidence_type=ev_type,
                inference_gene=r.get("inference_gene"),
                inference_score=score if score > 0 else None,
                pubmed_ids=r.get("pubmed_ids")
            )
        )

    if evidence_items:
        # Formulate clinical interpretation
        if has_therapeutic:
            clinical_interpretation = (
                f"**Direct Therapeutic Association:** {match_drug.raw_name} has curated direct therapeutic evidence "
                f"in CTD for {match_disease.raw_name} (documented in published clinical literature / approved indication)."
            )
            safety_guidance = (
                f"**Indication Note:** {match_drug.raw_name} is recognized in the biomedical literature as a therapeutic "
                f"agent for {match_disease.raw_name}. Always take as prescribed and monitor for response and tolerability."
            )
        elif has_marker_mechanism:
            clinical_interpretation = (
                f"**Mechanistic / Marker Association:** {match_drug.raw_name} is documented as an etiological marker or "
                f"mechanistically associated with {match_disease.raw_name} in CTD."
            )
            safety_guidance = (
                f"**Clinical Caution:** {match_drug.raw_name} has documented mechanistic links to {match_disease.raw_name}. "
                f"In patients diagnosed with or at risk for this condition, monitor organ function or adverse reactions closely. "
                "Consult the prescribing physician to verify dosage safety."
            )
        else:
            clinical_interpretation = (
                f"**Inferred Pathway Association:** {match_drug.raw_name} and {match_disease.raw_name} share "
                f"curated gene-network interactions (CTD inference score: {max_inference_score:.1f}). "
                "Notice: This represents computational biomolecular overlap and is NOT an established clinical contraindication."
            )
            safety_guidance = (
                f"**Biological Plausibility Note:** There is an inferred biomolecular connection between {match_drug.raw_name} and "
                f"{match_disease.raw_name}. This does not establish direct clinical causation or contraindication. "
                "Discuss potential risks with your healthcare provider."
            )

        return DrugDiseaseResult(
            interaction_type="drug_disease",
            drug=match_drug,
            disease=match_disease,
            match_status="known_interaction",
            association_found=True,
            is_therapeutic_indication=has_therapeutic,
            is_biomarker_or_mechanism=has_marker_mechanism,
            evidence_items=evidence_items,
            evidence_source="Comparative Toxicogenomics Database (CTD)",
            clinical_interpretation=clinical_interpretation,
            safety_guidance=safety_guidance,
            uncertainty_note="Evidence reflects curated chemical-disease scientific literature in CTD. Prescribing decisions require full clinical evaluation."
        )
    else:
        # No records found
        clinical_interpretation = (
            f"No direct or high-confidence computational association between {match_drug.raw_name} and "
            f"{match_disease.raw_name} was found in the CTD reference dataset."
        )
        safety_guidance = (
            f"**No Documented Association in CTD**\n\n"
            f"Our reference database has no curated link between **{match_drug.raw_name}** and **{match_disease.raw_name}**.\n\n"
            f"**Important Safety Warning:** Absence of evidence in CTD does **NOT** indicate that the drug is safe or contraindication-free "
            f"for patients with {match_disease.raw_name}. For instance, specific renal, hepatic, or cardiovascular contraindications "
            "may be specified in the official FDA drug monograph. Consult your physician or pharmacist before taking this drug."
        )

        return DrugDiseaseResult(
            interaction_type="drug_disease",
            drug=match_drug,
            disease=match_disease,
            match_status="no_matching_record",
            association_found=False,
            is_therapeutic_indication=False,
            is_biomarker_or_mechanism=False,
            evidence_items=[],
            evidence_source="Comparative Toxicogenomics Database (CTD)",
            clinical_interpretation=clinical_interpretation,
            safety_guidance=safety_guidance,
            uncertainty_note="Absence of an association in CTD does not mean safe. Full clinical drug monographs must be consulted."
        )

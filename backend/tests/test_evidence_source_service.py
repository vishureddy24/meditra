"""
Automated Test Suite for Clinical Evidence Source Registry and Validation Service.

Remediation Suite Covers:
  1. Authoritative registry metadata (DrugBank 6.0, CTD, DailyMed, openFDA, RxNav)
  2. Real URL construction without fabrication (None returned when no ID)
  3. Generic DrugBank publication URL not accepted as interaction-specific evidence
  4. Incorrectly shared / generic evidence URLs rejected
  5. Warfarin–grapefruit evidence classification (CYP3A4 vs CYP2C9, REVIEW_REQUIRED, moderate)
  6. Atorvastatin–grapefruit evidence classification (quantity-dependent disclosure, VERIFIED, moderate)
  7. CTD mechanistic association not classified as clinical contraindication (REVIEW_REQUIRED, mechanistic_association)
  8. CTD inferred gene association not classified as contraindication (INSUFFICIENT_EVIDENCE, inferred_gene_association)
  9. Standardized NOT_FOUND wording and safety disclaimer
  10. Missing exact source identifiers handling
  11. Conflicting evidence handling
  12. Decoupling of clinical severity from evidence quality
"""

import pytest

from app.services.evidence_source_service import (
    SOURCE_REGISTRY,
    VALID_EVIDENCE_STATUSES,
    VALID_EVIDENCE_QUALITIES,
    VALID_SEVERITIES,
    VALID_EVIDENCE_TYPES,
    ValidatedEvidenceRecord,
    build_drugbank_drug_url,
    build_ctd_chemical_url,
    build_pubmed_url,
    build_dailymed_url,
    sanitize_interaction_evidence_url,
    validate_ddi_evidence,
    validate_dfi_evidence,
    validate_ctd_drug_disease_evidence
)


# ─── 1. Registry & Taxonomy Integrity Tests ─────────────────────────────────────

def test_source_registry_completeness():
    required_sources = ["DRUGBANK_6", "CTD", "DAILYMED", "OPENFDA", "RXNAV"]
    for src in required_sources:
        assert src in SOURCE_REGISTRY
        meta = SOURCE_REGISTRY[src]
        assert "source_name" in meta
        assert "citation" in meta
        assert "publication_date" in meta
        assert "revision_date" in meta
        assert "licensing_notice" in meta
        assert meta["source_name"] is not None


def test_url_builders_real_identifiers():
    # DrugBank
    db_url = build_drugbank_drug_url("DB00682")
    assert db_url == "https://go.drugbank.com/drugs/DB00682"
    assert build_drugbank_drug_url(None) is None
    assert build_drugbank_drug_url("INVALID") is None

    # CTD
    ctd_url = build_ctd_chemical_url("C046983")
    assert ctd_url == "https://ctdbase.org/detail.go?type=chem&acc=C046983"
    assert build_ctd_chemical_url(None) is None

    # PubMed
    pm_url = build_pubmed_url("4519131")
    assert pm_url == "https://pubmed.ncbi.nlm.nih.gov/4519131/"
    assert build_pubmed_url(None) is None
    assert build_pubmed_url("invalid_non_numeric") is None

    # DailyMed
    dm_url = build_dailymed_url("a08f512b-3129-4d69-a61d-7a6fdf9cf9d7")
    assert "dailymed.nlm.nih.gov" in dm_url
    assert build_dailymed_url(None) is None


# ─── 2. DDI Evidence Validation Tests & Remediation Audits ─────────────────────

def test_validate_ddi_evidence_known_interaction():
    # DrugBank Row 58448: authentic interaction record
    raw_ddi = {
        "id": 58448,
        "drug1_orig": "Warfarin",
        "drug2_orig": "Acetylsalicylic acid",
        "mechanism": "increased_pharmacodynamic_activity",
        "description": "Warfarin may increase the anticoagulant activities of Acetylsalicylic acid."
    }
    rec = validate_ddi_evidence("Aspirin", "Warfarin", raw_ddi)

    # Part 2 Semantics: Decoupled severity, evidence quality, and 3-tier statuses
    assert rec.source_record_status == "VERIFIED"
    assert rec.clinical_evidence_status == "REVIEW_REQUIRED"
    assert rec.validation_status == "REVIEW_REQUIRED"
    assert rec.patient_specific_validation_status == "NOT_EVALUATED"
    assert rec.evidence_type == "curated_database_interaction"
    assert rec.clinical_severity == "major"
    assert rec.evidence_quality == "MODERATE"
    assert rec.evidence_quote == raw_ddi["description"]
    assert "DrugBank 6.0" in rec.source_name
    assert rec.source_identifier == "Warfarin:Acetylsalicylic acid"
    assert rec.source_organization == "DrugBank"
    # When no study-specific URL exists, source_url must be None (never generic paper URL)
    assert rec.source_url is None
    assert rec.licensing_notice is not None


def test_generic_drugbank_publication_url_not_accepted_as_interaction_evidence():
    """Requirement 1: Generic DrugBank 2024 NAR publication URL rejected as direct evidence."""
    generic_url = "https://academic.oup.com/nar/article/52/D1/D1265/7338784"
    raw_ddi = {
        "drug1_orig": "Aspirin",
        "drug2_orig": "Warfarin",
        "mechanism": "increased_anticoagulant_activity",
        "description": "Bleeding risk increased.",
        "source_url": generic_url
    }
    rec = validate_ddi_evidence("Aspirin", "Warfarin", raw_ddi)

    # Must reject generic paper URL
    assert rec.source_url is None
    assert any("Generic database publication URL rejected" in lim for lim in rec.limitations)


def test_incorrectly_shared_evidence_url_rejected():
    """Requirement 2: Generic / overview URLs are rejected by sanitizer."""
    assert sanitize_interaction_evidence_url("https://academic.oup.com/nar/article/52/D1/D1265/7338784") is None
    assert sanitize_interaction_evidence_url("https://academic.oup.com/nar/article/51/D1/D1257/6763442") is None
    assert sanitize_interaction_evidence_url("https://go.drugbank.com/") is None
    assert sanitize_interaction_evidence_url("") is None
    assert sanitize_interaction_evidence_url(None) is None
    # Valid study URL is preserved
    valid_study = "https://pubmed.ncbi.nlm.nih.gov/1751016/"
    assert sanitize_interaction_evidence_url(valid_study) == valid_study


def test_validate_ddi_evidence_not_found():
    rec = validate_ddi_evidence("Abacavir", "Abemaciclib", None)

    assert rec.validation_status == "NOT_FOUND"
    assert rec.evidence_type == "no_matching_record"
    assert rec.clinical_severity == "unknown"
    assert rec.evidence_quality == "INSUFFICIENT"
    assert rec.mechanism is None
    assert rec.clinical_management is None
    assert rec.source_url is None
    assert len(rec.limitations) >= 2
    assert "No matching interaction record was found" in rec.evidence_summary
    assert "This does not establish that the medication combination is safe" in rec.evidence_summary


def test_missing_exact_source_identifiers():
    """Requirement 8: Missing exact source identifiers handled with REVIEW_REQUIRED."""
    raw_ddi = {
        "drug1_orig": "",
        "drug2_orig": "",
        "description": "General unindexed interaction description."
    }
    rec = validate_ddi_evidence("UnknownMedA", "UnknownMedB", raw_ddi)
    assert rec.source_identifier is None
    assert rec.validation_status == "REVIEW_REQUIRED"
    assert any("Missing exact interaction source identifier" in lim for lim in rec.limitations)


def test_conflicting_evidence_handling():
    """Requirement 9: Conflicting evidence assigned CONFLICTING_EVIDENCE status."""
    raw_ddi = {
        "drug1_orig": "DrugA",
        "drug2_orig": "DrugB",
        "description": "Conflicting findings reported across clinical trials.",
        "is_conflicting": True
    }
    rec = validate_ddi_evidence("DrugA", "DrugB", raw_ddi)
    assert rec.validation_status == "CONFLICTING_EVIDENCE"
    assert rec.evidence_quality == "LOW"


# ─── 3. DFI Evidence Validation Tests & Grapefruit Audits ───────────────────────

def test_atorvastatin_grapefruit_evidence_classification():
    """Requirement 4: Atorvastatin–grapefruit distinguishes quantity-dependent exposure."""
    instructions = [
        {
            "instruction": "Avoid grapefruit products. Grapefruit products may increase the risk for atorvastatin related adverse effects such as myopathy and rhabdomyolysis.",
            "categories": ["grapefruit"],
            "reference": "DrugBank Food Interactions Corpus"
        }
    ]
    rec = validate_dfi_evidence("Atorvastatin", "grapefruit", instructions)

    assert rec.validation_status == "VERIFIED"
    assert rec.evidence_type == "clinically_relevant_precaution"
    assert rec.clinical_severity == "moderate"
    assert rec.evidence_quality == "HIGH"
    assert "quantity-dependent" in rec.evidence_summary.lower()
    assert rec.clinical_management is not None
    assert any("quantity-dependent" in lim for lim in rec.limitations)
    assert rec.source_url is None


def test_warfarin_grapefruit_evidence_classification():
    """Requirement 3: Warfarin–grapefruit reflects CYP3A4 vs CYP2C9 nuance without assuming major toxicity."""
    instructions = [
        {
            "instruction": "Avoid grapefruit products. They may interfere with warfarin metabolism and increase INR, increasing the risk of bleeding.",
            "categories": ["grapefruit"],
            "reference": "DrugBank Food Interactions Corpus"
        }
    ]
    rec = validate_dfi_evidence("Warfarin", "grapefruit", instructions)

    # Must be REVIEW_REQUIRED (not assumed major verified toxicity)
    assert rec.validation_status == "REVIEW_REQUIRED"
    assert rec.evidence_type == "clinically_relevant_precaution"
    assert rec.clinical_severity == "moderate"
    assert rec.evidence_quality == "MODERATE"
    assert "cyp3a4" in rec.evidence_summary.lower()
    assert "cyp2c9" in rec.evidence_summary.lower()
    assert rec.clinical_management is not None
    assert "consistent dietary habits" in rec.clinical_management.lower()
    assert any("equivocal" in lim.lower() for lim in rec.limitations)


def test_validate_dfi_evidence_unlisted_food():
    """Requirement 7: NOT_FOUND wording and safety disclaimer for DFI."""
    rec = validate_dfi_evidence("Atorvastatin", "watermelon", [])

    assert rec.validation_status == "NOT_FOUND"
    assert rec.evidence_type == "no_matching_record"
    assert rec.clinical_severity == "unknown"
    assert rec.evidence_quality == "INSUFFICIENT"
    assert "No matching food interaction record was found" in rec.evidence_summary
    assert "This does not establish that the combination is safe" in rec.evidence_summary


# ─── 4. CTD Semantic Fidelity & Drug-Disease Audits ─────────────────────────────

def test_unsupported_placeholder_pmid_12345678_rejected_and_downgraded():
    """
    Critical Audit:
    Investigates Metformin + Type 2 Diabetes with placeholder PMID 12345678.
    Actual article is 'Denpasar Declaration on Population and Development.' (1994, Bali).
    Unsupported citation MUST be rejected, source_url set to None, and status downgraded to REVIEW_REQUIRED.
    """
    evidence_items = [
        {
            "chemical_name": "Metformin",
            "chemical_id": "D008687",
            "disease_name": "Diabetes Mellitus, Type 2",
            "direct_evidence": "therapeutic",
            "pubmed_ids": "12345678"
        }
    ]
    rec = validate_ctd_drug_disease_evidence("Metformin", "Diabetes Mellitus, Type 2", evidence_items)

    # Must be downgraded because primary literature was rejected as unsupported
    assert rec.validation_status == "REVIEW_REQUIRED"
    assert rec.evidence_quality == "MODERATE"
    assert rec.evidence_type == "therapeutic_indication"
    # Unsupported citation URL must be stripped
    assert rec.source_url is None
    assert rec.source_identifier == "CTD:D008687"
    assert any("Unsupported citation rejected" in lim for lim in rec.limitations)
    assert any("Denpasar Declaration on Population and Development" in lim for lim in rec.limitations)


def test_validate_ctd_therapeutic_indication_verified_with_real_pmid():
    """
    Validates genuine curated therapeutic indication with real verified CTD PMID 10977010
    (Diabetes Care 2000: study on metformin in diabetic patients).
    """
    evidence_items = [
        {
            "chemical_name": "Metformin",
            "chemical_id": "D008687",
            "disease_name": "Diabetes Mellitus, Type 2",
            "direct_evidence": "therapeutic",
            "pubmed_ids": "10977010"
        }
    ]
    rec = validate_ctd_drug_disease_evidence("Metformin", "Diabetes Mellitus, Type 2", evidence_items)

    assert rec.validation_status == "VERIFIED"
    assert rec.evidence_type == "therapeutic_indication"
    assert rec.evidence_quality == "HIGH"
    assert rec.clinical_severity == "minor"
    assert rec.mechanism == "curated_therapeutic_indication"
    assert rec.source_url == "https://pubmed.ncbi.nlm.nih.gov/10977010/"
    assert rec.source_organization == "Comparative Toxicogenomics Database (CTD)"


def test_validate_ctd_mechanistic_association_not_contraindication():
    """Requirement 5: CTD mechanistic association not classified as clinical contraindication."""
    evidence_items = [
        {
            "chemical_name": "Aspirin",
            "chemical_id": "D001241",
            "disease_name": "Asthma",
            "direct_evidence": "marker/mechanism",
            "pubmed_ids": "1751016|3539408"
        }
    ]
    rec = validate_ctd_drug_disease_evidence("Aspirin", "Asthma", evidence_items)

    # Mechanistic association alone MUST NOT produce a clinically VERIFIED contraindication!
    assert rec.validation_status == "REVIEW_REQUIRED"
    assert rec.evidence_type == "mechanistic_association"
    assert rec.evidence_quality == "MODERATE"
    assert rec.clinical_severity == "moderate"
    assert rec.mechanism == "biomarker_or_mechanistic_association"
    assert rec.source_url == "https://pubmed.ncbi.nlm.nih.gov/1751016/"
    assert any("does not by itself establish clinical contraindication" in lim for lim in rec.limitations)


def test_validate_ctd_confirmed_aerd_is_contraindication():
    """Requirement: Confirmed AERD / Asthma, Aspirin-Induced is a major clinical contraindication."""
    evidence_items = [
        {
            "chemical_name": "Aspirin",
            "chemical_id": "D001241",
            "disease_name": "Asthma, Aspirin-Induced",
            "direct_evidence": "marker/mechanism",
            "pubmed_ids": "11720651|12063521"
        }
    ]
    rec = validate_ctd_drug_disease_evidence("Aspirin", "Asthma, Aspirin-Induced", evidence_items)

    assert rec.validation_status == "VERIFIED"
    assert rec.clinical_evidence_status == "VERIFIED"
    assert rec.evidence_type == "clinical_contraindication"
    assert rec.clinical_severity == "major"
    assert rec.evidence_quality == "HIGH"
    assert "cox1_inhibition" in rec.mechanism
    assert "11720651" in rec.source_identifier
    assert rec.source_url == "https://pubmed.ncbi.nlm.nih.gov/11720651/"


def test_validate_ctd_suspected_and_historical_aspirin_sensitivity():
    """Requirement: Suspected and historical sensitivities produce precautions, not confirmed contraindications."""
    evidence_items = [
        {
            "chemical_name": "Aspirin",
            "chemical_id": "D001241",
            "disease_name": "Asthma",
            "direct_evidence": "marker/mechanism",
            "pubmed_ids": "1751016"
        }
    ]

    # Suspected sensitivity
    rec_susp = validate_ctd_drug_disease_evidence("Aspirin", "Suspected Aspirin Sensitivity", evidence_items)
    assert rec_susp.validation_status == "REVIEW_REQUIRED"
    assert rec_susp.clinical_evidence_status == "UNCERTAIN"
    assert rec_susp.evidence_type == "suspected_sensitivity_precaution"
    assert rec_susp.clinical_severity == "moderate"

    # Historical sensitivity
    rec_hist = validate_ctd_drug_disease_evidence("Aspirin", "Historical Aspirin Sensitivity", evidence_items)
    assert rec_hist.validation_status == "REVIEW_REQUIRED"
    assert rec_hist.clinical_evidence_status == "REVIEW_REQUIRED"
    assert rec_hist.evidence_type == "historical_sensitivity_precaution"
    assert rec_hist.clinical_severity == "moderate"


def test_validate_ctd_inferred_gene_never_contraindication():
    """Requirement 6: Inferred gene association not classified as contraindication."""
    evidence_items = [
        {
            "chemical_name": "Metformin",
            "chemical_id": "D008687",
            "disease_name": "Breast Neoplasms",
            "direct_evidence": "",
            "inference_gene": "ESR1",
            "inference_score": 12.5,
            "pubmed_ids": ""
        }
    ]
    rec = validate_ctd_drug_disease_evidence("Metformin", "Breast Neoplasms", evidence_items)

    assert rec.validation_status == "INSUFFICIENT_EVIDENCE"
    assert rec.evidence_type == "inferred_gene_association"
    assert rec.evidence_quality == "LOW"
    assert rec.clinical_severity == "unknown"
    assert rec.mechanism == "computational_gene_network_inference"
    assert any("MUST NOT be treated as a clinical contraindication" in lim for lim in rec.limitations)


def test_validate_ctd_no_evidence():
    """Requirement 7: NOT_FOUND wording for Drug-Disease."""
    rec = validate_ctd_drug_disease_evidence("Metformin", "NonexistentDisorder999", [])

    assert rec.validation_status == "NOT_FOUND"
    assert rec.evidence_type == "no_matching_record"
    assert rec.clinical_severity == "unknown"
    assert rec.evidence_quality == "INSUFFICIENT"
    assert "No matching drug-disease interaction record was found" in rec.evidence_summary
    assert "This does not establish that the medication is safe in this condition" in rec.evidence_summary


# ─── 5. Decoupling Severity from Evidence Quality ───────────────────────────────

def test_severity_and_evidence_quality_remain_separate():
    """Requirement 10: Clinical severity and evidence quality are strictly decoupled."""
    # High quality, minor severity (therapeutic indication with real verified PMID)
    therap_items = [{
        "chemical_name": "Metformin",
        "chemical_id": "D008687",
        "disease_name": "Type 2 Diabetes",
        "direct_evidence": "therapeutic",
        "pubmed_ids": "10977010"
    }]
    rec_therap = validate_ctd_drug_disease_evidence("Metformin", "Type 2 Diabetes", therap_items)
    assert rec_therap.clinical_severity == "minor"
    assert rec_therap.evidence_quality == "HIGH"

    # Low quality, unknown severity (inferred gene)
    inferred_items = [{
        "chemical_name": "DrugX",
        "disease_name": "DiseaseY",
        "direct_evidence": "",
        "inference_gene": "GENE1",
        "inference_score": 5.0
    }]
    rec_inf = validate_ctd_drug_disease_evidence("DrugX", "DiseaseY", inferred_items)
    assert rec_inf.clinical_severity == "unknown"
    assert rec_inf.evidence_quality == "LOW"

    # Major severity, moderate evidence quality (Aspirin + Warfarin bleeding decoupled)
    raw_ddi = {
        "drug1_orig": "Aspirin",
        "drug2_orig": "Warfarin",
        "description": "Warfarin may increase the anticoagulant activities of Acetylsalicylic acid."
    }
    rec_ddi = validate_ddi_evidence("Aspirin", "Warfarin", raw_ddi)
    assert rec_ddi.clinical_severity == "major"
    assert rec_ddi.evidence_quality == "MODERATE"
    assert rec_ddi.clinical_evidence_status == "REVIEW_REQUIRED"

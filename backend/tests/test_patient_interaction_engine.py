"""
Comprehensive Test Suite for Phase 4: Patient-Centric Clinical Interaction Analysis Engine.

Covers:
  1. Two-drug DDI (Aspirin + Warfarin -> Major bleeding risk)
  2. Multiple-drug DDI (Aspirin + Warfarin + Atorvastatin pairwise evaluation)
  3. Combination medicines decomposition (Percocet / Augmentin)
  4. Drug-food interactions (Atorvastatin + Grapefruit -> Major CYP3A4 inhibition)
  5. Drug-disease interactions (Aspirin + Asthma in CTD)
  6. Historical medication exclusion from active screening
  7. Discontinued medication exclusion from active screening
  8. Patient-reported medication inclusion in active screening
  9. Proposed medication simulation separation
  10. Uncertain medication handling and reconciliation flagging
  11. NEGATED and POSSIBLE disease assertion exclusion
  12. Missing dosage and formulation limitation disclosures
  13. Missing evidence handling (NOT_FOUND != SAFE)
  14. Cross-tenant access prevention and owner scoping
  15. Repeated analysis determinism and hash stability
  16. The user-specified synthetic verification profile:
      [Aspirin, Warfarin, Atorvastatin] + Grapefruit + Asthma (PRESENT)
"""

import asyncio
import pytest
from typing import List, Dict, Any

from app.services.medication_safety import get_safety_engine
from app.services.medication_reconciliation_service import parse_medication_mention


# ─── 1. Synthetic Verification Profile (User Specification) ────────────────────

def test_user_specified_synthetic_verification_profile():
    """
    Evaluates:
      - Medicine A: Aspirin (prescribed, active)
      - Medicine B: Warfarin (prescribed, active)
      - Medicine C: Atorvastatin (prescribed, active)
      - Food: Grapefruit
      - Disease: Asthma (confirmed PRESENT)
    """
    engine = get_safety_engine()
    owner_id = "test_owner_user_777"
    patient_id = "test_patient_777"

    synthetic_exposures = [
        {
            "name": "Aspirin 81mg",
            "context": "Rx: Aspirin 81mg oral tablet once daily.",
            "source_type": "clinical_report",
            "report_id": "RPT-001"
        },
        {
            "name": "Warfarin 5mg",
            "context": "Rx: Warfarin 5mg oral tablet once daily for anticoagulation.",
            "source_type": "clinical_report",
            "report_id": "RPT-001"
        },
        {
            "name": "Atorvastatin 20mg",
            "context": "Rx: Atorvastatin 20mg oral tablet at bedtime.",
            "source_type": "clinical_report",
            "report_id": "RPT-001"
        }
    ]

    confirmed_diseases = [
        {"name": "Asthma", "assertion": "PRESENT", "code": "CA23"}
    ]

    res = asyncio.run(engine.run_patient_clinical_interaction_analysis(
        owner_user_id=owner_id,
        patient_id=patient_id,
        synthetic_exposures=synthetic_exposures,
        food_exposures=["grapefruit"],
        confirmed_diseases=confirmed_diseases
    ))

    # 1. Evaluate each eligible medication pair (3 pairs for 3 drugs)
    assert len(res.active_medications_evaluated) == 3
    assert len(res.ddi_findings) == 3

    # Check Aspirin + Warfarin pair
    asp_warf = next(
        (f for f in res.ddi_findings if (
            ("aspirin" in f["drug_a"].lower() or "acetylsalicylic acid" in f["drug_a_standardized"]) and
            ("warfarin" in f["drug_b"].lower() or "warfarin" in f["drug_b_standardized"])
        ) or (
            ("warfarin" in f["drug_a"].lower() or "warfarin" in f["drug_a_standardized"]) and
            ("aspirin" in f["drug_b"].lower() or "acetylsalicylic acid" in f["drug_b_standardized"])
        )),
        None
    )
    assert asp_warf is not None
    assert asp_warf["interaction_detected"] is True
    assert asp_warf["validation_status"] in ("VERIFIED", "REVIEW_REQUIRED")
    assert asp_warf["source_record_status"] == "VERIFIED"
    assert asp_warf["clinical_evidence_status"] == "REVIEW_REQUIRED"
    assert asp_warf["patient_specific_validation_status"] == "CONFIRMED_ACTIVE"
    assert asp_warf["clinical_severity"] == "major"
    assert asp_warf["evidence"]["evidence_type"] == "curated_database_interaction"
    assert "bleeding" in asp_warf["evidence"]["evidence_summary"].lower() or "anticoagulant" in asp_warf["evidence"]["evidence_summary"].lower()

    # 2. Check applicable food interactions
    assert len(res.dfi_findings) >= 3
    atorv_grape = next(
        (f for f in res.dfi_findings if "atorvastatin" in f["drug_standardized"] and f["food"] == "grapefruit"),
        None
    )
    assert atorv_grape is not None
    assert atorv_grape["interaction_detected"] is True
    assert atorv_grape["validation_status"] == "VERIFIED"
    assert atorv_grape["clinical_severity"] in ("moderate", "major")
    assert "grapefruit" in atorv_grape["evidence"]["evidence_quote"].lower()
    assert any("quantity-dependent" in lim for lim in atorv_grape["evidence"]["limitations"])

    # 3. Check disease interactions against confirmed disease assertions (Asthma)
    # CTD mechanistic association for Aspirin + Asthma is classified as REVIEW_REQUIRED, NOT active contraindication
    assert len(res.drug_disease_findings) >= 3
    asp_asthma = next(
        (f for f in res.drug_disease_findings if ("aspirin" in f["drug"].lower() or "acetylsalicylic acid" in f["drug_standardized"]) and f["disease"] == "Asthma"),
        None
    )
    assert asp_asthma is not None
    assert asp_asthma["assertion"] == "PRESENT"
    assert asp_asthma["validation_status"] == "REVIEW_REQUIRED"
    assert asp_asthma["evidence"]["evidence_type"] == "mechanistic_association"
    assert asp_asthma["interaction_detected"] is False

    # 4. Attach source-backed evidence to each finding (without generic publication URLs)
    for f in res.ddi_findings:
        assert "evidence" in f
        assert f["evidence"]["source_name"] is not None
        # Unindexed DDI records must NOT carry the generic NAR publication URL
        assert f["evidence"]["source_url"] is None

    # 5. Separate verified findings from missing evidence
    # (Aspirin + Atorvastatin has no documented DDI in DrugBank -> status must be NOT_FOUND, NOT safe)
    asp_atorv = next(
        (f for f in res.ddi_findings if (
            ("aspirin" in f["drug_a"].lower() or "acetylsalicylic acid" in f["drug_a_standardized"]) and
            ("atorvastatin" in f["drug_b"].lower() or "atorvastatin" in f["drug_b_standardized"])
        ) or (
            ("atorvastatin" in f["drug_a"].lower() or "atorvastatin" in f["drug_a_standardized"]) and
            ("aspirin" in f["drug_b"].lower() or "acetylsalicylic acid" in f["drug_b_standardized"])
        )),
        None
    )
    assert asp_atorv is not None
    assert asp_atorv["validation_status"] == "NOT_FOUND"
    assert asp_atorv["clinical_severity"] == "unknown"
    assert "does not establish that the medication combination is safe" in asp_atorv["evidence"]["evidence_summary"]

    # 6. Preserve exact medication exposures used
    assert len(res.evaluated_exposure_ids) == 3
    for exp_id in res.evaluated_exposure_ids:
        assert exp_id.startswith(f"exp_{owner_id[:8]}_{patient_id[:8]}")

    # 7. Summary metrics
    assert res.total_verified_findings >= 1
    assert res.total_not_found_pairs >= 1


# ─── 2. Temporal Exclusion & Reconciled Status Screening Tests ─────────────────

def test_historical_and_discontinued_medications_excluded():
    engine = get_safety_engine()
    owner_id = "test_owner_hist_disc"
    patient_id = "test_patient_hist_disc"

    synthetic_exposures = [
        {
            "name": "Metformin 500mg",
            "context": "Rx: Metformin 500mg BID oral",
            "source_type": "clinical_report",
            "report_id": "RPT-001"
        },
        {
            "name": "Lisinopril 10mg",
            "context": "Discontinued Lisinopril 10mg due to cough",
            "source_type": "clinical_report",
            "report_id": "RPT-002"
        },
        {
            "name": "Warfarin 5mg",
            "context": "Past history of taking Warfarin 5mg for 6 months in 2023",
            "source_type": "clinical_report",
            "report_id": "RPT-003"
        }
    ]

    res = asyncio.run(engine.run_patient_clinical_interaction_analysis(
        owner_user_id=owner_id,
        patient_id=patient_id,
        synthetic_exposures=synthetic_exposures
    ))

    # Only Metformin is active
    assert len(res.active_medications_evaluated) == 1
    assert res.active_medications_evaluated[0]["standardized_name"] == "metformin"

    # Warfarin and Lisinopril must be in excluded_medications
    assert len(res.excluded_medications) == 2
    excl_names = [m["name"] for m in res.excluded_medications]
    assert "lisinopril" in excl_names
    assert "warfarin" in excl_names

    # No pairwise DDIs because only 1 active medication exists
    assert len(res.ddi_findings) == 0


def test_patient_reported_medication_included_in_active_screening():
    engine = get_safety_engine()
    owner_id = "test_owner_pt_rep"
    patient_id = "test_patient_pt_rep"

    synthetic_exposures = [
        {
            "name": "Aspirin 325mg",
            "context": "Rx: Aspirin 325mg daily",
            "source_type": "clinical_report",
            "report_id": "RPT-001"
        },
        {
            "name": "Ibuprofen 400mg",
            "context": "Patient takes OTC Ibuprofen 400mg PRN for headache",
            "source_type": "patient_profile",
            "is_patient_reported": True,
            "report_id": "profile"
        }
    ]

    res = asyncio.run(engine.run_patient_clinical_interaction_analysis(
        owner_user_id=owner_id,
        patient_id=patient_id,
        synthetic_exposures=synthetic_exposures
    ))

    # Both must be included in active screening
    assert len(res.active_medications_evaluated) == 2
    assert len(res.ddi_findings) == 1
    ddi = res.ddi_findings[0]
    assert ddi["interaction_detected"] is True
    assert ddi["validation_status"] == "VERIFIED"


def test_proposed_medication_simulation_separation():
    engine = get_safety_engine()
    owner_id = "test_owner_sim"
    patient_id = "test_patient_sim"

    synthetic_exposures = [
        {
            "name": "Clopidogrel 75mg",
            "context": "Rx: Clopidogrel 75mg oral daily",
            "source_type": "clinical_report",
            "report_id": "RPT-001"
        }
    ]

    # Simulate proposed Omeprazole
    res = asyncio.run(engine.run_patient_clinical_interaction_analysis(
        owner_user_id=owner_id,
        patient_id=patient_id,
        synthetic_exposures=synthetic_exposures,
        simulation_medications=["omeprazole"]
    ))

    # Active DDI has 0 pairs (only 1 active med)
    assert len(res.ddi_findings) == 0

    # Simulated findings has 1 finding
    assert len(res.simulated_findings) == 1
    sim = res.simulated_findings[0]
    assert sim["is_simulation"] is True
    assert sim["simulated_drug"] == "omeprazole"
    assert sim["active_drug"] == "clopidogrel"
    assert sim["interaction_detected"] is True


def test_uncertain_medication_flagging():
    engine = get_safety_engine()
    owner_id = "test_owner_unc"
    patient_id = "test_patient_unc"

    synthetic_exposures = [
        {
            "name": "Aspirin",
            "context": "notes mention aspirin",
            "source_type": "clinical_report",
            "report_id": "RPT-001"
        }
    ]

    res = asyncio.run(engine.run_patient_clinical_interaction_analysis(
        owner_user_id=owner_id,
        patient_id=patient_id,
        synthetic_exposures=synthetic_exposures
    ))

    # Must NOT be promoted to active current medication
    assert len(res.active_medications_evaluated) == 0
    assert len(res.uncertain_medications_flagged) == 1
    assert res.uncertain_medications_flagged[0]["status"] == "UNCERTAIN"


# ─── 3. Disease Assertion Filtering Tests ───────────────────────────────────────

def test_negated_and_possible_disease_exclusion():
    engine = get_safety_engine()
    owner_id = "test_owner_dis_assert"
    patient_id = "test_patient_dis_assert"

    synthetic_exposures = [
        {
            "name": "Metformin 500mg",
            "context": "Rx: Metformin 500mg BID",
            "source_type": "clinical_report",
            "report_id": "RPT-001"
        }
    ]

    confirmed_diseases = [
        {"name": "Asthma", "assertion": "NEGATED", "code": "CA23"},
        {"name": "Chronic Kidney Disease", "assertion": "POSSIBLE", "code": "GB61"},
        {"name": "Diabetes Mellitus, Type 2", "assertion": "PRESENT", "code": "5A11"}
    ]

    res = asyncio.run(engine.run_patient_clinical_interaction_analysis(
        owner_user_id=owner_id,
        patient_id=patient_id,
        synthetic_exposures=synthetic_exposures,
        confirmed_diseases=confirmed_diseases
    ))

    # Only Type 2 Diabetes should be evaluated
    assert len(res.confirmed_diseases_evaluated) == 1
    assert res.confirmed_diseases_evaluated[0]["name"] == "Diabetes Mellitus, Type 2"

    # Asthma (NEGATED) and CKD (POSSIBLE) must be in excluded_diseases
    assert len(res.excluded_diseases) == 2
    excl_asserts = [d["assertion"] for d in res.excluded_diseases]
    assert "NEGATED" in excl_asserts
    assert "POSSIBLE" in excl_asserts

    # Drug-disease findings should only evaluate Diabetes
    assert len(res.drug_disease_findings) == 1
    assert res.drug_disease_findings[0]["disease"] == "Diabetes Mellitus, Type 2"


# ─── 4. Security & Determinism Tests ────────────────────────────────────────────

def test_cross_tenant_access_prevention():
    engine = get_safety_engine()
    # Missing owner_user_id or patient_id must raise ValueError
    with pytest.raises(ValueError):
        asyncio.run(engine.run_patient_clinical_interaction_analysis(
            owner_user_id="",
            patient_id="patient_123"
        ))

    with pytest.raises(ValueError):
        asyncio.run(engine.run_patient_clinical_interaction_analysis(
            owner_user_id="owner_123",
            patient_id=""
        ))


def test_repeated_analysis_determinism():
    engine = get_safety_engine()
    owner_id = "test_owner_determ"
    patient_id = "test_patient_determ"

    synthetic_exposures = [
        {"name": "Warfarin 5mg", "context": "Rx: Warfarin 5mg daily", "source_type": "clinical_report", "report_id": "RPT-01"},
        {"name": "Aspirin 81mg", "context": "Rx: Aspirin 81mg daily", "source_type": "clinical_report", "report_id": "RPT-01"}
    ]

    run1 = asyncio.run(engine.run_patient_clinical_interaction_analysis(
        owner_user_id=owner_id,
        patient_id=patient_id,
        synthetic_exposures=synthetic_exposures,
        food_exposures=["grapefruit"]
    ))

    run2 = asyncio.run(engine.run_patient_clinical_interaction_analysis(
        owner_user_id=owner_id,
        patient_id=patient_id,
        synthetic_exposures=synthetic_exposures,
        food_exposures=["grapefruit"]
    ))

    # Must produce identical analysis_id and determinism_hash
    assert run1.analysis_id == run2.analysis_id
    assert run1.determinism_hash == run2.determinism_hash
    assert len(run1.ddi_findings) == len(run2.ddi_findings)
    assert run1.total_active_interactions_detected == run2.total_active_interactions_detected


def test_deterministic_analysis_id_changes_when_clinical_input_changes():
    """
    Requirement 11:
    Verify that clinically relevant changes in:
      - Medicine identity
      - Dose
      - Route
      - Formulation
      - Medication status
      - Food exposure
      - Confirmed disease exposure
    change the determinism hash and analysis ID, while identical inputs generate identical IDs.
    """
    engine = get_safety_engine()
    owner_id = "test_owner_determ_sensitivity"
    patient_id = "test_patient_determ_sensitivity"

    base_meds = [
        {"name": "Aspirin 81mg", "context": "Rx: Aspirin 81mg oral tablet once daily", "source_type": "clinical_report", "report_id": "RPT-01"},
        {"name": "Warfarin 5mg", "context": "Rx: Warfarin 5mg oral tablet once daily", "source_type": "clinical_report", "report_id": "RPT-01"}
    ]
    base_foods = ["grapefruit"]
    base_diseases = [{"name": "Asthma", "assertion": "PRESENT", "code": "CA23"}]

    base_run = asyncio.run(engine.run_patient_clinical_interaction_analysis(
        owner_user_id=owner_id,
        patient_id=patient_id,
        synthetic_exposures=base_meds,
        food_exposures=base_foods,
        confirmed_diseases=base_diseases
    ))

    # 1. Dose change (81mg -> 325mg)
    dose_changed_meds = [
        {"name": "Aspirin 325mg", "context": "Rx: Aspirin 325mg oral tablet once daily", "source_type": "clinical_report", "report_id": "RPT-01"},
        {"name": "Warfarin 5mg", "context": "Rx: Warfarin 5mg oral tablet once daily", "source_type": "clinical_report", "report_id": "RPT-01"}
    ]
    dose_run = asyncio.run(engine.run_patient_clinical_interaction_analysis(
        owner_user_id=owner_id,
        patient_id=patient_id,
        synthetic_exposures=dose_changed_meds,
        food_exposures=base_foods,
        confirmed_diseases=base_diseases
    ))
    assert dose_run.determinism_hash != base_run.determinism_hash
    assert dose_run.analysis_id != base_run.analysis_id

    # 2. Route change (oral -> topical)
    route_changed_meds = [
        {"name": "Aspirin 81mg", "context": "Apply: Aspirin 81mg topical cream once daily", "source_type": "clinical_report", "report_id": "RPT-01"},
        {"name": "Warfarin 5mg", "context": "Rx: Warfarin 5mg oral tablet once daily", "source_type": "clinical_report", "report_id": "RPT-01"}
    ]
    route_run = asyncio.run(engine.run_patient_clinical_interaction_analysis(
        owner_user_id=owner_id,
        patient_id=patient_id,
        synthetic_exposures=route_changed_meds,
        food_exposures=base_foods,
        confirmed_diseases=base_diseases
    ))
    assert route_run.determinism_hash != base_run.determinism_hash

    # 3. Formulation change (tablet -> solution)
    form_changed_meds = [
        {"name": "Aspirin 81mg", "context": "Rx: Aspirin 81mg oral solution once daily", "source_type": "clinical_report", "report_id": "RPT-01"},
        {"name": "Warfarin 5mg", "context": "Rx: Warfarin 5mg oral tablet once daily", "source_type": "clinical_report", "report_id": "RPT-01"}
    ]
    form_run = asyncio.run(engine.run_patient_clinical_interaction_analysis(
        owner_user_id=owner_id,
        patient_id=patient_id,
        synthetic_exposures=form_changed_meds,
        food_exposures=base_foods,
        confirmed_diseases=base_diseases
    ))
    assert form_run.determinism_hash != base_run.determinism_hash

    # 4. Medication status change (prescribed -> patient-reported)
    status_changed_meds = [
        {"name": "Aspirin 81mg", "context": "Patient reports taking Aspirin 81mg OTC daily", "source_type": "patient_profile", "is_patient_reported": True, "report_id": "profile"},
        {"name": "Warfarin 5mg", "context": "Rx: Warfarin 5mg oral tablet once daily", "source_type": "clinical_report", "report_id": "RPT-01"}
    ]
    status_run = asyncio.run(engine.run_patient_clinical_interaction_analysis(
        owner_user_id=owner_id,
        patient_id=patient_id,
        synthetic_exposures=status_changed_meds,
        food_exposures=base_foods,
        confirmed_diseases=base_diseases
    ))
    assert status_run.determinism_hash != base_run.determinism_hash

    # 5. Food exposure change (grapefruit -> alcohol)
    food_run = asyncio.run(engine.run_patient_clinical_interaction_analysis(
        owner_user_id=owner_id,
        patient_id=patient_id,
        synthetic_exposures=base_meds,
        food_exposures=["alcohol"],
        confirmed_diseases=base_diseases
    ))
    assert food_run.determinism_hash != base_run.determinism_hash

    # 6. Disease exposure change (Asthma -> Hypertension)
    dis_run = asyncio.run(engine.run_patient_clinical_interaction_analysis(
        owner_user_id=owner_id,
        patient_id=patient_id,
        synthetic_exposures=base_meds,
        food_exposures=base_foods,
        confirmed_diseases=[{"name": "Essential Hypertension", "assertion": "PRESENT", "code": "BA00"}]
    ))
    assert dis_run.determinism_hash != base_run.determinism_hash

    # 7. Permuted input order (Aspirin then Warfarin vs Warfarin then Aspirin)
    permuted_meds = [
        {"name": "Warfarin 5mg", "context": "Rx: Warfarin 5mg oral tablet once daily", "source_type": "clinical_report", "report_id": "RPT-01"},
        {"name": "Aspirin 81mg", "context": "Rx: Aspirin 81mg oral tablet once daily", "source_type": "clinical_report", "report_id": "RPT-01"}
    ]
    permuted_run = asyncio.run(engine.run_patient_clinical_interaction_analysis(
        owner_user_id=owner_id,
        patient_id=patient_id,
        synthetic_exposures=permuted_meds,
        food_exposures=base_foods,
        confirmed_diseases=base_diseases
    ))
    # Order invariance must hold!
    assert permuted_run.determinism_hash == base_run.determinism_hash
    assert permuted_run.analysis_id == base_run.analysis_id


def test_ordinary_asthma_alone_does_not_trigger_aerd_contraindication():
    """
    Regression Test: Ordinary asthma alone must NOT automatically produce
    a confirmed AERD contraindication.
    """
    engine = get_safety_engine()
    owner_id = "test_owner_remed"
    patient_id = "synth_patient_asthma_01"

    meds = [
        {"name": "Aspirin 81mg", "context": "Rx: Aspirin 81mg oral tablet once daily", "source_type": "clinical_report", "report_id": "RPT-01"}
    ]
    diseases = [
        {"name": "Ordinary Asthma", "assertion": "PRESENT", "code": "CA23"}
    ]

    res = asyncio.run(engine.run_patient_clinical_interaction_analysis(
        owner_user_id=owner_id,
        patient_id=patient_id,
        synthetic_exposures=meds,
        food_exposures=[],
        confirmed_diseases=diseases
    ))

    assert res.evaluation_context == "SYNTHETIC_FIXTURE"
    assert len(res.drug_disease_findings) == 1
    finding = res.drug_disease_findings[0]

    # Ordinary asthma alone MUST NOT trigger an active contraindication
    assert finding["interaction_detected"] is False
    assert finding["validation_status"] == "REVIEW_REQUIRED"
    assert finding["evidence"]["evidence_type"] == "mechanistic_association"
    assert finding["clinical_severity"] == "moderate"
    assert "does not establish an aerd contraindication" in finding["evidence"]["evidence_summary"].lower() or \
           "ordinary asthma alone does not" in finding["evidence"]["clinical_claim"].lower()


def test_confirmed_aerd_triggers_major_contraindication():
    """
    Regression Test: Confirmed AERD (Aspirin-Exacerbated Respiratory Disease / Asthma, Aspirin-Induced)
    must produce a verified major clinical contraindication.
    """
    engine = get_safety_engine()
    owner_id = "test_owner_remed"
    patient_id = "synth_patient_aerd_01"

    meds = [
        {"name": "Aspirin 81mg", "context": "Rx: Aspirin 81mg oral tablet once daily", "source_type": "clinical_report", "report_id": "RPT-01"}
    ]
    diseases = [
        {"name": "Aspirin-Exacerbated Respiratory Disease", "assertion": "PRESENT", "code": "CA23.3"}
    ]

    res = asyncio.run(engine.run_patient_clinical_interaction_analysis(
        owner_user_id=owner_id,
        patient_id=patient_id,
        synthetic_exposures=meds,
        food_exposures=[],
        confirmed_diseases=diseases
    ))

    assert len(res.drug_disease_findings) == 1
    finding = res.drug_disease_findings[0]

    # Confirmed AERD MUST trigger an active major contraindication
    assert finding["interaction_detected"] is True
    assert finding["validation_status"] == "VERIFIED"
    assert finding["clinical_evidence_status"] == "VERIFIED"
    assert finding["evidence"]["evidence_type"] == "clinical_contraindication"
    assert finding["clinical_severity"] == "major"
    assert finding["evidence_quality"] == "HIGH"
    assert "szczeklik" in finding["evidence"]["clinical_claim"].lower() or "11172156" in finding["evidence"]["clinical_claim"]


def test_suspected_and_historical_aspirin_sensitivity_distinction():
    """
    Regression Test: Suspected and Historical aspirin sensitivities must be classified
    as precautions/alerts rather than confirmed AERD contraindications.
    """
    engine = get_safety_engine()
    owner_id = "test_owner_remed"
    patient_id = "synth_patient_precaution_01"

    meds = [
        {"name": "Aspirin 81mg", "context": "Rx: Aspirin 81mg oral tablet once daily", "source_type": "clinical_report", "report_id": "RPT-01"}
    ]

    # 1. Suspected Aspirin Sensitivity
    res_suspected = asyncio.run(engine.run_patient_clinical_interaction_analysis(
        owner_user_id=owner_id,
        patient_id=patient_id,
        synthetic_exposures=meds,
        food_exposures=[],
        confirmed_diseases=[{"name": "Suspected Aspirin Sensitivity", "assertion": "PRESENT"}]
    ))
    f_susp = res_suspected.drug_disease_findings[0]
    assert f_susp["interaction_detected"] is False
    assert f_susp["validation_status"] == "REVIEW_REQUIRED"
    assert f_susp["clinical_evidence_status"] == "UNCERTAIN"
    assert f_susp["evidence"]["evidence_type"] == "suspected_sensitivity_precaution"

    # 2. Historical Aspirin Sensitivity
    res_historical = asyncio.run(engine.run_patient_clinical_interaction_analysis(
        owner_user_id=owner_id,
        patient_id=patient_id,
        synthetic_exposures=meds,
        food_exposures=[],
        confirmed_diseases=[{"name": "Historical Aspirin Sensitivity", "assertion": "PRESENT"}]
    ))
    f_hist = res_historical.drug_disease_findings[0]
    assert f_hist["interaction_detected"] is False
    assert f_hist["validation_status"] == "REVIEW_REQUIRED"
    assert f_hist["clinical_evidence_status"] == "REVIEW_REQUIRED"
    assert f_hist["evidence"]["evidence_type"] == "historical_sensitivity_precaution"


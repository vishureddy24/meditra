"""
Unified Medication Safety Engine for MediTra AI.
Coordinates:
  1. Drug-Drug Interactions (DDI)
  2. Drug-Food Interactions (DFI)
  3. Drug-Disease Evidence (CTD)
  4. Comprehensive multi-medication patient safety profiling
"""

import hashlib
import itertools
import logging
import re
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any

from app.services.medication_safety.schemas import (
    DDICheckRequest,
    DDIResult,
    DFICheckRequest,
    DFIResult,
    DrugDiseaseCheckRequest,
    DrugDiseaseResult,
    ComprehensiveSafetyCheckRequest,
    ComprehensiveSafetyResult,
    PatientInteractionAnalysisResult,
)
from app.services.medication_safety.ddi_service import (
    check_drug_drug_interaction,
    classify_interaction_text
)
from app.services.medication_safety.dfi_service import (
    check_drug_food_interaction,
    categorize_food_term
)
from app.services.medication_safety.drug_disease_service import check_drug_disease_evidence
from app.services.medication_safety.normalization import (
    canonicalize_condition_name,
    get_entity_match_info,
    is_lab_biomarker,
    is_ocr_noise_condition,
)
from app.services.medication_safety.retrieval import lookup_ddi, lookup_dfi, lookup_ctd_disease
from app.services.evidence_source_service import (
    validate_ddi_evidence,
    validate_dfi_evidence,
    validate_ctd_drug_disease_evidence,
    ValidatedEvidenceRecord
)

logger = logging.getLogger(__name__)


class MedicationSafetyEngine:
    """
    Facade providing high-level medication safety analysis across all interaction domains.
    """

    def check_ddi(self, drug_a: str, drug_b: str) -> DDIResult:
        """Evaluates interaction between two drugs."""
        if is_lab_biomarker(drug_a) or is_lab_biomarker(drug_b):
            biomarker = drug_a if is_lab_biomarker(drug_a) else drug_b
            return DDIResult(
                drug_a=get_entity_match_info(drug_a, entity_type="drug"),
                drug_b=get_entity_match_info(drug_b, entity_type="drug"),
                match_status="non_pharmaceutical_biomarker",
                interaction_detected=False,
                mechanism_category="insufficient_evidence",
                description=(
                    f"'{biomarker}' is a laboratory biomarker/analyte, not a pharmaceutical medication, "
                    "and is excluded from drug-drug interaction screening."
                ),
                safety_guidance=(
                    f"No drug-drug interaction check applies because '{biomarker}' is a laboratory test result."
                ),
            )
        return check_drug_drug_interaction(drug_a, drug_b)

    def check_dfi(self, drug: str, food: Optional[str] = None) -> DFIResult:
        """Evaluates food/dietary interaction for a drug."""
        return check_drug_food_interaction(drug, food)

    def check_drug_disease(self, drug: str, disease: str) -> DrugDiseaseResult:
        """Evaluates clinical evidence between a drug and a medical condition."""
        if is_lab_biomarker(drug):
            return DrugDiseaseResult(
                drug=get_entity_match_info(drug, entity_type="drug"),
                disease=get_entity_match_info(disease, entity_type="disease"),
                match_status="non_pharmaceutical_biomarker",
                association_found=False,
                clinical_interpretation=(
                    f"'{drug}' is a laboratory biomarker/analyte, not an administered medication, "
                    "and is excluded from drug-disease contraindication screening."
                ),
                safety_guidance=(
                    f"No drug-disease contraindication screening applies because '{drug}' is a laboratory biomarker."
                ),
                uncertainty_note="Laboratory analytes do not undergo medication safety contraindication screening.",
            )
        return check_drug_disease_evidence(drug, disease)

    def check_comprehensive_safety(
        self,
        medicines: List[str],
        conditions: Optional[List[str]] = None,
        foods: Optional[List[str]] = None
    ) -> ComprehensiveSafetyResult:
        """
        Executes an end-to-end multi-entity safety screening:
          - All pairwise DDI checks across prescribed medications
          - All DFI checks for each medication (and specified foods)
          - All Drug-Condition checks for each medication against patient chronic conditions
        """
        clean_meds = list(
            dict.fromkeys(
                [
                    m.strip()
                    for m in (medicines or [])
                    if m and m.strip() and not is_lab_biomarker(m)
                ]
            )
        )
        clean_conds = list(
            dict.fromkeys(
                [
                    canonicalize_condition_name(c.strip())
                    for c in (conditions or [])
                    if c and c.strip() and not is_lab_biomarker(c) and not is_ocr_noise_condition(c)
                ]
            )
        )
        clean_foods = list(dict.fromkeys([f.strip() for f in (foods or []) if f and f.strip()]))

        ddi_results: List[DDIResult] = []
        dfi_results: List[DFIResult] = []
        drug_disease_results: List[DrugDiseaseResult] = []

        # 1. Pairwise DDI Checks
        if len(clean_meds) >= 2:
            for d1, d2 in itertools.combinations(clean_meds, 2):
                res = self.check_ddi(d1, d2)
                ddi_results.append(res)
        elif len(clean_meds) == 1:
            # Self-check / single drug notice
            pass

        # 2. DFI Checks
        for med in clean_meds:
            if clean_foods:
                for food in clean_foods:
                    dfi_results.append(self.check_dfi(med, food))
            else:
                # General food guidance check
                dfi_results.append(self.check_dfi(med, None))

        # 3. Drug-Disease Checks
        for med in clean_meds:
            for cond in clean_conds:
                drug_disease_results.append(self.check_drug_disease(med, cond))

        # Aggregate counts
        total_ddi_found = sum(1 for r in ddi_results if r.interaction_detected)
        total_dfi_found = sum(1 for r in dfi_results if r.interaction_detected)
        total_disease_evidence_found = sum(1 for r in drug_disease_results if r.association_found)

        # Formulate executive summary
        summary_lines = []
        summary_lines.append(
            f"Evaluated {len(clean_meds)} medications, {len(clean_conds)} conditions, and {len(clean_foods)} food items."
        )
        if total_ddi_found > 0:
            summary_lines.append(f"⚠️ **{total_ddi_found} Drug-Drug interaction(s)** identified requiring clinical attention.")
        else:
            summary_lines.append("✅ No documented Drug-Drug interactions found among the specified medications.")

        if total_dfi_found > 0:
            summary_lines.append(f"⚠️ **{total_dfi_found} Food/Dietary interaction(s)** identified.")
        else:
            summary_lines.append("ℹ️ No specific food interactions identified in the reference corpus.")

        if total_disease_evidence_found > 0:
            summary_lines.append(f"📊 **{total_disease_evidence_found} Disease association(s)** retrieved from CTD.")
        else:
            summary_lines.append("ℹ️ No direct CTD chemical-disease associations documented for the queried conditions.")

        summary_text = "\n\n".join(summary_lines)

        overall_safety_disclaimer = (
            "MediTra AI Medication Safety Intelligence is intended for clinical reference and patient education. "
            "It does not replace professional medical judgment, comprehensive pharmacy screening, or doctor consultation. "
            "Never stop, start, or modify prescription dosages without consulting a licensed physician or pharmacist."
        )

        return ComprehensiveSafetyResult(
            summary=summary_text,
            total_ddi_found=total_ddi_found,
            total_dfi_found=total_dfi_found,
            total_disease_evidence_found=total_disease_evidence_found,
            ddi_results=ddi_results,
            dfi_results=dfi_results,
            drug_disease_results=drug_disease_results,
            overall_safety_disclaimer=overall_safety_disclaimer
        )

    async def run_patient_clinical_interaction_analysis(
        self,
        owner_user_id: str,
        patient_id: str,
        synthetic_exposures: Optional[List[Dict[str, Any]]] = None,
        simulation_medications: Optional[List[str]] = None,
        food_exposures: Optional[List[str]] = None,
        confirmed_diseases: Optional[List[Dict[str, Any]]] = None,
        reconciliation_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        evaluation_context: Optional[str] = None
    ) -> PatientInteractionAnalysisResult:
        """
        Authoritative patient-centric clinical interaction screening engine:
          1. Reconciles longitudinal medication records into 6 temporal statuses.
          2. Screens CURRENTLY_PRESCRIBED and PATIENT_REPORTED medications.
          3. Excludes HISTORICAL and DISCONTINUED medications.
          4. Flags UNCERTAIN medications for reconciliation.
          5. Screens against PRESENT confirmed diseases (excludes NEGATED/POSSIBLE/HISTORICAL).
          6. Evaluates applicable food exposures.
          7. Returns validated evidence with citations and zero fabricated claims.
        """
        if not owner_user_id or not patient_id:
            raise ValueError("owner_user_id and patient_id are required for patient interaction analysis.")

        # 0. Evaluation Context Identification (Fail-Closed Synthetic vs Authenticated Patient)
        clean_pid = str(patient_id or "").strip().lower()
        clean_oid = str(owner_user_id or "").strip().lower()
        is_synthetic = bool(
            synthetic_exposures is not None or
            (evaluation_context is not None and evaluation_context.strip().upper() != "AUTHENTICATED_PATIENT") or
            any(clean_pid.startswith(p) for p in ("synth", "fixture", "test_synth", "mock", "temp_synth")) or
            any(clean_oid.startswith(p) for p in ("synth", "fixture", "test_synth", "mock", "temp_synth")) or
            clean_oid in ("", "n8n_pipeline_agent", "system", "anonymous", "mock_owner", "test_owner")
        )
        eval_context = "SYNTHETIC_FIXTURE" if is_synthetic else "AUTHENTICATED_PATIENT"

        # 1. Authoritative Medication Reconciliation
        from app.services.medication_reconciliation_service import (
            reconcile_patient_medications,
            get_latest_reconciliation
        )
        reconciled = await reconcile_patient_medications(
            owner_user_id=owner_user_id,
            patient_id=patient_id,
            synthetic_exposures=synthetic_exposures,
            reconciliation_id=reconciliation_id
        )

        current_meds = [
            m
            for m in reconciled.get("current_medications", [])
            if not is_lab_biomarker(m.get("standardized_name") or m.get("raw_name") or "")
        ]
        hist_meds = [
            m
            for m in reconciled.get("historical_medications", [])
            if not is_lab_biomarker(m.get("standardized_name") or m.get("raw_name") or "")
        ]
        disc_meds = [
            m
            for m in reconciled.get("discontinued_medications", [])
            if not is_lab_biomarker(m.get("standardized_name") or m.get("raw_name") or "")
        ]
        prop_meds = [
            m
            for m in reconciled.get("proposed_medications", [])
            if not is_lab_biomarker(m.get("standardized_name") or m.get("raw_name") or "")
        ]
        unc_meds = [
            m
            for m in reconciled.get("uncertain_medications", [])
            if not is_lab_biomarker(m.get("standardized_name") or m.get("raw_name") or "")
        ]

        # 2. Excluded Medications Audit
        excluded_medications = []
        for m in hist_meds:
            excluded_medications.append({
                "name": m.get("standardized_name") or m.get("raw_name"),
                "status": "HISTORICAL",
                "reason": "Documented as prior therapy; excluded from active current interaction screening."
            })
        for m in disc_meds:
            excluded_medications.append({
                "name": m.get("standardized_name") or m.get("raw_name"),
                "status": "DISCONTINUED",
                "reason": "Explicitly discontinued or withdrawn; excluded from active current interaction screening."
            })

        # 3. Uncertain Medications Flagged
        uncertain_flagged = []
        for m in unc_meds:
            uncertain_flagged.append({
                "name": m.get("standardized_name") or m.get("raw_name"),
                "status": "UNCERTAIN",
                "reason": "Temporal status or dosage unconfirmed from clinical text alone; requires clinical reconciliation before safety evaluation.",
                "limitations": m.get("limitations", [])
            })

        # 4. Disease Assertion Filtering
        confirmed_diseases_eval = []
        seen_confirmed_keys = set()
        excluded_diseases = []
        for d in (confirmed_diseases or []):
            d_name = d.get("name") or d.get("entity") or d.get("disease", "")
            if not d_name or is_lab_biomarker(d_name) or is_ocr_noise_condition(d_name):
                continue
            canonical_d = canonicalize_condition_name(d_name)
            assertion = str(d.get("assertion", "PRESENT")).upper()
            if assertion == "PRESENT":
                c_key = canonical_d.lower()
                if c_key in seen_confirmed_keys:
                    continue
                seen_confirmed_keys.add(c_key)
                confirmed_diseases_eval.append({
                    "name": d_name,
                    "canonical_name": canonical_d,
                    "assertion": "PRESENT",
                    "code": d.get("code") or d.get("icd11_code")
                })
            else:
                excluded_diseases.append({
                    "name": canonical_d,
                    "assertion": assertion,
                    "reason": f"Excluded from active contraindication screening due to {assertion} assertion status."
                })

        # 5. Food Exposures
        clean_foods = list(dict.fromkeys([f.strip().lower() for f in (food_exposures or []) if f and f.strip()]))
        if not clean_foods and (food_exposures is not None and len(food_exposures) == 0):
            clean_foods = []
        elif not clean_foods:
            clean_foods = ["grapefruit", "alcohol"]

        evaluated_exposure_ids = [m.get("exposure_id") for m in current_meds if m.get("exposure_id")]

        # 6. Pairwise DDI Checks
        ddi_findings = []
        if len(current_meds) >= 2:
            for med1, med2 in itertools.combinations(current_meds, 2):
                d1_raw = med1.get("raw_name") or med1.get("standardized_name")
                d2_raw = med2.get("raw_name") or med2.get("standardized_name")
                d1_norm = med1.get("standardized_name") or d1_raw
                d2_norm = med2.get("standardized_name") or d2_raw

                raw_ddi = lookup_ddi(d1_norm, d2_norm)
                aux_mech = None
                if raw_ddi and raw_ddi.get("description"):
                    aux_mech, _ = classify_interaction_text(raw_ddi["description"])

                ev_record = validate_ddi_evidence(d1_raw, d2_raw, raw_ddi, auxiliary_model_category=aux_mech)

                ddi_findings.append({
                    "drug_a": d1_raw,
                    "drug_b": d2_raw,
                    "drug_a_standardized": d1_norm,
                    "drug_b_standardized": d2_norm,
                    "drug_a_exposure_id": med1.get("exposure_id"),
                    "drug_b_exposure_id": med2.get("exposure_id"),
                    "drug_a_dose": med1.get("dose_and_frequency"),
                    "drug_b_dose": med2.get("dose_and_frequency"),
                    "interaction_detected": (
                        ev_record.validation_status in ("VERIFIED", "REVIEW_REQUIRED")
                        and ev_record.clinical_severity in ("major", "moderate")
                    ),
                    "validation_status": ev_record.validation_status,
                    "source_record_status": getattr(ev_record, "source_record_status", "VERIFIED"),
                    "clinical_evidence_status": getattr(ev_record, "clinical_evidence_status", ev_record.validation_status),
                    "patient_specific_validation_status": "CONFIRMED_ACTIVE",
                    "evaluation_context": eval_context,
                    "clinical_severity": ev_record.clinical_severity,
                    "evidence_quality": ev_record.evidence_quality,
                    "evidence": ev_record.model_dump()
                })

        # 7. Food Interaction Checks
        dfi_findings = []
        for med in current_meds:
            med_norm = med.get("standardized_name") or med.get("raw_name")
            all_dfi = lookup_dfi(med_norm)

            for food in clean_foods:
                matched_inst = []
                cats = categorize_food_term(food)
                for inst in all_dfi:
                    inst_cats = inst.get("categories", [])
                    if any(c in inst_cats for c in cats) or food in inst.get("instruction", "").lower():
                        matched_inst.append(inst)

                ev_dfi = validate_dfi_evidence(med_norm, food, matched_inst)
                dfi_findings.append({
                    "drug": med.get("raw_name") or med_norm,
                    "drug_standardized": med_norm,
                    "food": food,
                    "exposure_id": med.get("exposure_id"),
                    "drug_dose": med.get("dose_and_frequency"),
                    "interaction_detected": (
                        ev_dfi.validation_status in ("VERIFIED", "REVIEW_REQUIRED")
                        and ev_dfi.clinical_severity in ("major", "moderate")
                    ),
                    "validation_status": ev_dfi.validation_status,
                    "source_record_status": getattr(ev_dfi, "source_record_status", "VERIFIED"),
                    "clinical_evidence_status": getattr(ev_dfi, "clinical_evidence_status", ev_dfi.validation_status),
                    "patient_specific_validation_status": "CONFIRMED_ACTIVE",
                    "evaluation_context": eval_context,
                    "clinical_severity": ev_dfi.clinical_severity,
                    "evidence_quality": ev_dfi.evidence_quality,
                    "evidence": ev_dfi.model_dump()
                })

        # 8. Drug-Disease Contraindication Checks
        drug_disease_findings = []
        for med in current_meds:
            med_norm = med.get("standardized_name") or med.get("raw_name")
            med_raw = med.get("raw_name") or med_norm

            for dis in confirmed_diseases_eval:
                dis_name = dis["name"]
                dd_res = check_drug_disease_evidence(med_raw, dis_name)
                ev_dd = validate_ctd_drug_disease_evidence(
                    med_raw,
                    dis_name,
                    [item.model_dump() for item in dd_res.evidence_items]
                )

                drug_disease_findings.append({
                    "drug": med_raw,
                    "drug_standardized": med_norm,
                    "disease": dis_name,
                    "exposure_id": med.get("exposure_id"),
                    "assertion": "PRESENT",
                    "interaction_detected": (
                        ev_dd.validation_status in ("VERIFIED", "REVIEW_REQUIRED") and
                        ev_dd.clinical_severity in ("major", "moderate") and
                        ev_dd.evidence_type in ("clinical_contraindication", "clinically_relevant_precaution")
                    ),
                    "validation_status": ev_dd.validation_status,
                    "source_record_status": getattr(ev_dd, "source_record_status", "VERIFIED"),
                    "clinical_evidence_status": getattr(ev_dd, "clinical_evidence_status", ev_dd.validation_status),
                    "patient_specific_validation_status": "CONFIRMED_ACTIVE",
                    "evaluation_context": eval_context,
                    "clinical_severity": ev_dd.clinical_severity,
                    "evidence_quality": ev_dd.evidence_quality,
                    "evidence": ev_dd.model_dump()
                })

        # 9. Simulation for Proposed Medications
        simulated_findings = []
        candidate_sims = list(simulation_medications or []) + [m.get("standardized_name") for m in prop_meds]
        for sim_drug in candidate_sims:
            if not sim_drug or is_lab_biomarker(sim_drug):
                continue
            sim_match = get_entity_match_info(sim_drug, "drug")
            sim_norm = sim_match.normalized_name if sim_match and sim_match.normalized_name else sim_drug
            for active in current_meds:
                act_name = active.get("standardized_name") or active.get("raw_name")
                act_match = get_entity_match_info(act_name, "drug")
                act_norm = act_match.normalized_name if act_match and act_match.normalized_name else act_name
                raw_sim_ddi = lookup_ddi(sim_norm, act_norm)
                if not raw_sim_ddi:
                    raw_sim_ddi = lookup_ddi(sim_drug, act_name)
                sim_ev = validate_ddi_evidence(sim_drug, act_name, raw_sim_ddi)
                simulated_findings.append({
                    "simulated_drug": sim_drug,
                    "active_drug": act_name,
                    "is_simulation": True,
                    "interaction_detected": (sim_ev.validation_status in ("VERIFIED", "REVIEW_REQUIRED")),
                    "validation_status": sim_ev.validation_status,
                    "clinical_severity": sim_ev.clinical_severity,
                    "evidence": sim_ev.model_dump()
                })

        # 10. Summary Metrics & Deterministic Hash
        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()

        total_active_detected = (
            sum(1 for d in ddi_findings if d["interaction_detected"]) +
            sum(1 for f in dfi_findings if f["interaction_detected"]) +
            sum(1 for dis in drug_disease_findings if dis["interaction_detected"])
        )
        total_verified = (
            sum(1 for d in ddi_findings if d["validation_status"] == "VERIFIED") +
            sum(1 for f in dfi_findings if f["validation_status"] == "VERIFIED") +
            sum(1 for dis in drug_disease_findings if dis["validation_status"] == "VERIFIED")
        )
        total_not_found = (
            sum(1 for d in ddi_findings if d["validation_status"] == "NOT_FOUND") +
            sum(1 for f in dfi_findings if f["validation_status"] == "NOT_FOUND") +
            sum(1 for dis in drug_disease_findings if dis["validation_status"] == "NOT_FOUND")
        )

        med_entries = []
        for m in current_meds:
            s_name = (m.get("standardized_name") or m.get("raw_name") or "").strip().lower()
            r_name = (m.get("raw_name") or "").strip().lower()
            dose = (m.get("dose_and_frequency") or m.get("dose") or "").strip().lower()
            route = (m.get("route") or "").strip().lower()
            form = (m.get("dosage_form") or "").strip().lower()
            status = (m.get("medication_status") or "").strip().upper()
            med_entries.append(f"{s_name}|{r_name}|{dose}|{route}|{form}|{status}")
        med_entries.sort()

        food_entries = sorted([f.strip().lower() for f in clean_foods])
        disease_entries = sorted([f"{d.get('name', '').strip().lower()}|{str(d.get('code') or '').strip().upper()}" for d in confirmed_diseases_eval])

        # Deterministic snapshot anchor: caller-specified idempotency_key or reconciliation_id
        recon_id = str(reconciliation_id or reconciled.get("reconciliation_id") or "snapshot").strip()
        snapshot_anchor = str(idempotency_key or recon_id).strip()

        # Deterministic identity formula strictly scoped by tenant, patient, snapshot anchor, and clinical inputs
        hash_payload = (
            f"TENANT:{owner_user_id.strip()}:{patient_id.strip()}:"
            f"SNAPSHOT:{snapshot_anchor}:"
            f"MEDS[{';'.join(med_entries)}]:"
            f"FOODS[{';'.join(food_entries)}]:"
            f"DISEASES[{';'.join(disease_entries)}]"
        )
        determ_hash = hashlib.sha256(hash_payload.encode("utf-8")).hexdigest()
        clean_oid_slug = re.sub(r'[^a-zA-Z0-9]+', '', owner_user_id)[:8]
        clean_pid_slug = re.sub(r'[^a-zA-Z0-9]+', '', patient_id)[:8]
        analysis_id = f"pia_{clean_oid_slug}_{clean_pid_slug}_{determ_hash[:16]}"

        overall_disclaimer = (
            "MediTra AI Clinical Interaction Intelligence provides evidence-backed decision support. "
            "Findings reflect documented interactions in DrugBank 6.0 and curated CTD biomedical literature. "
            "Absence of an interaction record does NOT guarantee clinical safety. Professional physician or pharmacist review is advised."
        )

        return PatientInteractionAnalysisResult(
            analysis_id=analysis_id,
            owner_user_id=owner_user_id,
            patient_id=patient_id,
            analysis_timestamp=now_iso,
            evaluation_context=eval_context,
            reconciliation_id=reconciled.get("reconciliation_id"),
            evaluated_exposure_ids=evaluated_exposure_ids,
            active_medications_evaluated=current_meds,
            excluded_medications=excluded_medications,
            confirmed_diseases_evaluated=confirmed_diseases_eval,
            excluded_diseases=excluded_diseases,
            foods_evaluated=clean_foods,
            ddi_findings=ddi_findings,
            dfi_findings=dfi_findings,
            drug_disease_findings=drug_disease_findings,
            simulated_findings=simulated_findings,
            uncertain_medications_flagged=uncertain_flagged,
            total_active_interactions_detected=total_active_detected,
            total_verified_findings=total_verified,
            total_not_found_pairs=total_not_found,
            overall_safety_disclaimer=overall_disclaimer,
            determinism_hash=determ_hash
        )



# Singleton instance
_ENGINE_INSTANCE: Optional[MedicationSafetyEngine] = None

def get_safety_engine() -> MedicationSafetyEngine:
    """Returns singleton MedicationSafetyEngine instance."""
    global _ENGINE_INSTANCE
    if _ENGINE_INSTANCE is None:
        _ENGINE_INSTANCE = MedicationSafetyEngine()
    return _ENGINE_INSTANCE

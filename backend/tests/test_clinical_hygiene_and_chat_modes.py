import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.services import chat_service, medication_reconciliation_service, patient_context_service
from app.services.evidence_source_service import validate_ctd_drug_disease_evidence
from app.services.medication_reconciliation_service import (
    get_latest_reconciliation,
    reconcile_patient_medications,
)
from app.services.medication_safety.normalization import (
    canonicalize_condition_name,
    deduplicate_conditions,
    is_lab_biomarker,
    is_ocr_noise_condition,
    is_test_report_record,
    is_valid_pharmaceutical_medication,
)
from app.services.medication_safety.safety_engine import MedicationSafetyEngine
from app.services.patient_context_service import (
    classify_question_intent,
    get_patient_relevant_context,
)


class _FakeCursor:
    def __init__(self, docs: List[Dict[str, Any]]):
        self._docs = list(docs)
        self._idx = 0

    def sort(self, field: str, direction: int = -1):
        reverse = direction < 0
        self._docs.sort(key=lambda d: str(d.get(field) or ""), reverse=reverse)
        return self

    def limit(self, count: int):
        self._docs = self._docs[:count]
        return self

    def __aiter__(self):
        self._idx = 0
        return self

    async def __anext__(self) -> Dict[str, Any]:
        if self._idx >= len(self._docs):
            raise StopAsyncIteration
        item = self._docs[self._idx]
        self._idx += 1
        return item

    async def to_list(self, length: Optional[int] = None) -> List[Dict[str, Any]]:
        if length is None:
            return list(self._docs)
        return list(self._docs[:length])


class _FakeCollection:
    def __init__(self, docs: Optional[List[Dict[str, Any]]] = None):
        self.docs: List[Dict[str, Any]] = list(docs or [])

    def _matches(self, doc: Dict[str, Any], query: Dict[str, Any]) -> bool:
        for k, v in (query or {}).items():
            if k == "$or" and isinstance(v, list):
                if not any(self._matches(doc, sub) for sub in v):
                    return False
                continue
            if isinstance(v, dict) and "$in" in v:
                if doc.get(k) not in v["$in"]:
                    return False
                continue
            if doc.get(k) != v:
                return False
        return True

    async def find_one(self, query: Dict[str, Any], sort=None, projection=None):
        matched = [d for d in self.docs if self._matches(d, query)]
        if not matched:
            return None
        if sort:
            field, direction = sort[0]
            matched.sort(key=lambda d: str(d.get(field) or ""), reverse=(direction < 0))
        return dict(matched[0])

    def find(self, query: Dict[str, Any], projection=None):
        matched = [dict(d) for d in self.docs if self._matches(d, query)]
        return _FakeCursor(matched)

    async def insert_one(self, doc: Dict[str, Any]):
        self.docs.append(dict(doc))

        class _Res:
            inserted_id = doc.get("_id", "fake-id")

        return _Res()

    async def update_one(self, query: Dict[str, Any], update: Dict[str, Any], upsert: bool = False):
        for i, d in enumerate(self.docs):
            if self._matches(d, query):
                if "$set" in update:
                    self.docs[i].update(update["$set"])
                if "$push" in update:
                    for pk, pv in update["$push"].items():
                        arr = self.docs[i].setdefault(pk, [])
                        if isinstance(pv, dict) and "$each" in pv:
                            arr.extend(pv["$each"])
                        else:
                            arr.append(pv)
                return
        if upsert:
            new_doc = dict(query)
            if "$set" in update:
                new_doc.update(update["$set"])
            if "$setOnInsert" in update:
                new_doc.update(update["$setOnInsert"])
            self.docs.append(new_doc)


def test_lab_biomarker_vs_pharmaceutical_classification():
    biomarkers = [
        "blood glucose",
        "Total Cholesterol",
        "cholesterol",
        "LDL",
        "HDL",
        "triglycerides",
        "serum creatinine",
        "HbA1c",
        "Troponin",
        "CK-MB",
        "BNP",
        "eGFR",
        "Blood Glucose 148 mg/dL",
        "2.5 ng/mL",
        "12 pg/mL",
        "5.6 mmol/L",
        "44 U/L",
    ]
    for item in biomarkers:
        assert is_lab_biomarker(item) is True, f"Expected lab biomarker: {item}"
        assert is_valid_pharmaceutical_medication(item) is False, f"Should reject biomarker as med: {item}"

    real_meds = [
        "Metformin",
        "Atorvastatin",
        "Aspirin",
        "Warfarin",
        "Lisinopril",
        "Potassium Chloride",
    ]
    for med in real_meds:
        assert is_lab_biomarker(med) is False, f"Should not flag real med as biomarker: {med}"
        assert is_valid_pharmaceutical_medication(med) is True, f"Expected valid med: {med}"


def test_safety_engine_excludes_lab_biomarkers_and_cleans_conditions():
    engine = MedicationSafetyEngine()

    ddi_res = engine.check_ddi("Blood Glucose", "Metformin")
    assert ddi_res.interaction_detected is False
    assert ddi_res.mechanism_category == "insufficient_evidence"
    assert ddi_res.match_status == "non_pharmaceutical_biomarker"
    assert "biomarker" in ddi_res.description.lower()

    dd_res = engine.check_drug_disease("Total Cholesterol", "Type 2 Diabetes Mellitus")
    assert dd_res.association_found is False
    assert dd_res.match_status == "non_pharmaceutical_biomarker"
    assert "aspirin" not in dd_res.clinical_interpretation.lower()

    comp = engine.check_comprehensive_safety(
        medicines=[
            "Blood Glucose",
            "Total Cholesterol",
            "Serum Creatinine",
            "Aspirin",
            "Warfarin",
        ],
        conditions=[
            "Essential Hypertension",
            "essental hypertension",
            "Essential hypertension, unspecified",
            "short",
            "fst",
            "ooason",
            "pr",
            "di",
            "Blood Glucose",
        ],
    )
    assert "Evaluated 2 medications, 1 conditions" in comp.summary
    for finding in comp.ddi_results:
        assert finding.drug_a.normalized_name not in {"blood glucose", "total cholesterol", "serum creatinine"}
        assert finding.drug_b.normalized_name not in {"blood glucose", "total cholesterol", "serum creatinine"}
    for finding in comp.drug_disease_results:
        assert finding.drug.normalized_name not in {"blood glucose", "total cholesterol", "serum creatinine"}
        assert finding.disease.raw_name == "Essential Hypertension"


def test_generic_ctd_template_has_no_aspirin_or_asthma_leakage():
    res_glucose = validate_ctd_drug_disease_evidence(
        drug="Blood Glucose",
        disease="Type 2 Diabetes Mellitus",
        evidence_items=[{"evidence_type": "marker/mechanism", "source": "CTD"}],
    )
    assert res_glucose.evidence_type == "mechanistic_association"
    lower_summary = (res_glucose.evidence_summary or "").lower()
    lower_claim = (res_glucose.clinical_claim or "").lower()
    lower_mgmt = (res_glucose.clinical_management or "").lower()
    combined_glucose = f"{lower_summary} {lower_claim} {lower_mgmt}"
    assert "aspirin" not in combined_glucose
    assert "ordinary asthma" not in combined_glucose
    assert "nsaid" not in combined_glucose
    assert "aerd" not in combined_glucose

    res_metformin = validate_ctd_drug_disease_evidence(
        drug="Metformin",
        disease="Acidosis, Lactic",
        evidence_items=[{"evidence_type": "marker/mechanism", "source": "CTD"}],
    )
    combined_met = f"{res_metformin.evidence_summary} {res_metformin.clinical_claim} {res_metformin.clinical_management}".lower()
    assert "aspirin" not in combined_met
    assert "ordinary asthma" not in combined_met

    res_aspirin_asthma = validate_ctd_drug_disease_evidence(
        drug="Aspirin",
        disease="Asthma",
        evidence_items=[{"evidence_type": "marker/mechanism", "source": "CTD"}],
    )
    combined_asa = f"{res_aspirin_asthma.evidence_summary} {res_aspirin_asthma.clinical_claim} {res_aspirin_asthma.clinical_management}".lower()
    assert "aerd" in combined_asa


def test_condition_deduplication_and_test_report_detection():
    assert is_ocr_noise_condition("short") is True
    assert is_ocr_noise_condition("fst") is True
    assert is_ocr_noise_condition("ooason") is True
    assert is_ocr_noise_condition("pr") is True
    assert is_ocr_noise_condition("di") is True
    assert is_ocr_noise_condition("Blood Glucose") is True
    assert canonicalize_condition_name("essental hypertension") == "Essential Hypertension"
    assert canonicalize_condition_name("Essential hypertension, unspecified") == "Essential Hypertension"

    deduped = deduplicate_conditions([
        {"entity": "Essential Hypertension", "assertion": "PRESENT"},
        {"entity": "essental hypertension", "assertion": "PRESENT"},
        {"entity": "Essential Nyperenso", "assertion": "PRESENT"},
        {"entity": "Hypertension", "assertion": "PRESENT"},
        {"entity": "Essential hypertension, unspecified", "assertion": "PRESENT"},
        {"entity": "Abetes Mos", "assertion": "PRESENT"},
        {"entity": "Abet Mattis", "assertion": "PRESENT"},
        {"entity": "Type 2", "assertion": "PRESENT"},
        {"entity": "Hyperpidamia", "assertion": "PRESENT"},
        {"entity": "Hyperpsemi “", "assertion": "PRESENT"},
        {"entity": "Hyperlipoproteinaemia", "assertion": "PRESENT"},
        {"entity": "Wall Stemi", "assertion": "PRESENT"},
        {"entity": "Injury Of Heart", "assertion": "PRESENT"},
        {"entity": "Acute St Elevation Myocardial Infarction [Anterior Wall Of Heart]", "assertion": "PRESENT"},
        {"entity": "Shortness Of", "assertion": "PRESENT"},
        {"entity": "Chest Pain", "assertion": "PRESENT"},
        {"entity": "Shortness Of Breath", "assertion": "PRESENT"},
        {"entity": "Intermittent Fatigue", "assertion": "PRESENT"},
        {"entity": "Increased Thirst", "assertion": "PRESENT"},
        {"entity": "Occasional Headaches", "assertion": "PRESENT"},
        {"entity": "short", "assertion": "PRESENT"},
        {"entity": "fst", "assertion": "PRESENT"},
        {"entity": "ooason", "assertion": "PRESENT"},
        {"entity": "pr", "assertion": "PRESENT"},
        {"entity": "di", "assertion": "PRESENT"},
        {"entity": "Blood Glucose 148 mg/dL", "assertion": "PRESENT"},
        {"entity": "Type 2 Diabetes Mellitus", "assertion": "PRESENT"},
    ])
    names = [c["entity"] for c in deduped]
    assert names == [
        "Essential Hypertension",
        "Type 2 Diabetes Mellitus",
        "Hyperlipidemia",
        "Acute ST-Elevation Myocardial Infarction (STEMI)",
    ]

    assert is_test_report_record("#test-rpt-101") is True
    assert is_test_report_record("test-rpt-1") is True
    assert is_test_report_record("test-run-championship") is True
    assert is_test_report_record("test-screenshot-fix") is True
    assert is_test_report_record({"report_id": "#test-run-001"}) is True
    assert is_test_report_record({"file_id": "#test-scr-abc"}) is True
    assert is_test_report_record({"file_id": "test-run-auto-gold"}) is True
    assert is_test_report_record({"original_filename": "Medical_Report_test-scr.pdf"}) is True
    assert is_test_report_record({"report_id": "rpt-real-01", "is_test": True}) is True
    assert is_test_report_record({"report_id": "rpt-real-01", "is_test": False}) is False


@pytest.mark.anyio
async def test_reconciliation_excludes_lab_biomarkers_from_regex_and_legacy_snapshots(monkeypatch):
    reports_col = _FakeCollection([
        {
            "file_id": "rpt-real-01",
            "report_id": "rpt-real-01",
            "patient_id": "pat-1",
            "uid": "pat-1",
            "owner_user_id": "user-1",
            "status": "processed",
            "is_test": False,
            "clean_text": (
                "LAB PANEL\n"
                "Blood Glucose 148 mg/dL\n"
                "Total Cholesterol 234 mg/dL\n"
                "Serum Creatinine 1.05 mg/dL\n"
                "CURRENT MEDICATIONS\n"
                "Metformin 500 mg twice daily\n"
                "Atorvastatin 20 mg once daily\n"
            ),
            "created_at": "2026-12-01T10:00:00Z",
        },
        {
            "file_id": "#test-rpt-999",
            "report_id": "#test-rpt-999",
            "patient_id": "pat-1",
            "uid": "pat-1",
            "owner_user_id": "user-1",
            "status": "processed",
            "clean_text": "Warfarin 5 mg daily",
            "created_at": "2026-12-01T11:00:00Z",
        },
    ])
    entities_col = _FakeCollection([
        {
            "report_id": "rpt-real-01",
            "patient_id": "pat-1",
            "uid": "pat-1",
            "entity_type": "MEDICINE",
            "standardized_name": "Blood Glucose",
            "source_text": "Blood Glucose 148 mg/dL",
            "section": "CURRENT MEDICATIONS",
            "temporal_status": "CURRENT",
            "assertion": "PRESENT",
        },
        {
            "report_id": "rpt-real-01",
            "patient_id": "pat-1",
            "uid": "pat-1",
            "entity_type": "MEDICINE",
            "standardized_name": "Metformin",
            "source_text": "Metformin 500 mg",
            "section": "CURRENT MEDICATIONS",
            "temporal_status": "CURRENT",
            "assertion": "PRESENT",
        },
    ])
    profiles_col = _FakeCollection([{"uid": "pat-1", "patient_id": "pat-1", "owner_user_id": "user-1"}])
    history_col = _FakeCollection([
        {
            "reconciliation_id": "legacy-rec-1",
            "patient_id": "pat-1",
            "owner_user_id": "user-1",
            "timestamp": "2026-12-01T09:00:00Z",
            "current_medications": [
                {"standardized_name": "Blood Glucose", "raw_name": "Blood Glucose 148 mg/dL"},
                {"standardized_name": "Total Cholesterol", "raw_name": "Total Cholesterol 234 mg/dL"},
                {"standardized_name": "Metformin", "raw_name": "Metformin 500 mg"},
            ],
            "historical_medications": [],
            "discontinued_medications": [],
            "proposed_medications": [],
            "uncertain_medications": [],
            "all_exposures": [
                {"standardized_name": "Blood Glucose", "raw_name": "Blood Glucose 148 mg/dL"},
                {"standardized_name": "Metformin", "raw_name": "Metformin 500 mg"},
            ],
            "audit_trail": [],
            "medication_count": 3,
        }
    ])

    monkeypatch.setattr(medication_reconciliation_service, "reports_collection", lambda: reports_col)
    monkeypatch.setattr(medication_reconciliation_service, "medical_entities_collection", lambda: entities_col)
    monkeypatch.setattr(
        medication_reconciliation_service,
        "standardized_medical_entities_collection",
        lambda: _FakeCollection([]),
    )
    monkeypatch.setattr(medication_reconciliation_service, "patient_profiles_collection", lambda: profiles_col)
    monkeypatch.setattr(
        medication_reconciliation_service,
        "medication_reconciliation_history_collection",
        lambda: history_col,
    )

    legacy = await get_latest_reconciliation("user-1", "pat-1")
    assert legacy is not None
    assert [m["standardized_name"] for m in legacy["current_medications"]] == ["Metformin"]

    reconciled = await reconcile_patient_medications(owner_user_id="user-1", patient_id="pat-1")
    current_names = {str(m["standardized_name"]).lower() for m in reconciled["current_medications"]}
    assert current_names == {"metformin", "atorvastatin"}
    assert "blood glucose" not in current_names
    assert "total cholesterol" not in current_names
    assert "serum creatinine" not in current_names
    assert "warfarin" not in current_names


def test_intent_classification_two_mode_routing():
    for q in [
        "What medications and medical conditions are currently on my record?",
        "What medications am I taking?",
        "What is my glucose level?",
        "What is Atorvastatin for?",
    ]:
        intent = classify_question_intent(q)
        assert intent["needs_medication_safety"] is False, f"Expected Direct Mode for: {q}"

    for q in [
        "Verify my medications for interactions",
        "Verify my prescriptions",
        "Check for drug interactions",
        "Can I take aspirin with warfarin?",
        "Are my active medications safe?",
    ]:
        intent = classify_question_intent(q)
        assert intent["needs_medication_safety"] is True, f"Expected Verification Mode for: {q}"


@pytest.mark.anyio
async def test_two_mode_chatbot_direct_vs_verification_and_hygiene(monkeypatch):
    reports_col = _FakeCollection([
        {
            "file_id": "rpt-real-01",
            "report_id": "rpt-real-01",
            "patient_id": "pat-1",
            "uid": "pat-1",
            "owner_user_id": "user-1",
            "status": "processed",
            "original_filename": "CityCare_Panel.pdf",
            "is_test": False,
            "created_at": "2026-12-01T10:00:00Z",
        },
        {
            "file_id": "#test-rpt-888",
            "report_id": "#test-rpt-888",
            "patient_id": "pat-1",
            "uid": "pat-1",
            "owner_user_id": "user-1",
            "status": "processed",
            "original_filename": "Synthetic_Test.pdf",
            "created_at": "2026-12-01T11:00:00Z",
        },
    ])
    std_entities_col = _FakeCollection([
        {
            "patient_id": "pat-1",
            "report_id": "rpt-real-01",
            "entity_type": "MEDICINE",
            "standardized_name": "Metformin",
            "source_text": "Metformin 500 mg",
            "dosage": "500 mg",
            "frequency": "twice daily",
            "assertion": "PRESENT",
        },
        {
            "patient_id": "pat-1",
            "report_id": "rpt-real-01",
            "entity_type": "MEDICINE",
            "standardized_name": "Atorvastatin",
            "source_text": "Atorvastatin 20 mg",
            "dosage": "20 mg",
            "frequency": "once daily",
            "assertion": "PRESENT",
        },
        {
            "patient_id": "pat-1",
            "report_id": "rpt-real-01",
            "entity_type": "MEDICINE",
            "standardized_name": "Blood Glucose",
            "source_text": "Blood Glucose 148 mg/dL",
            "assertion": "PRESENT",
        },
        {
            "patient_id": "pat-1",
            "report_id": "rpt-real-01",
            "entity_type": "LAB_TEST",
            "standardized_name": "Total Cholesterol",
            "source_text": "Total Cholesterol 234 mg/dL",
            "value": "234",
            "unit": "mg/dL",
            "assertion": "PRESENT",
        },
        {
            "patient_id": "pat-1",
            "report_id": "rpt-real-01",
            "entity_type": "LAB_TEST",
            "standardized_name": "Serum Creatinine",
            "source_text": "Serum Creatinine 1.05 mg/dL",
            "value": "1.05",
            "unit": "mg/dL",
            "assertion": "PRESENT",
        },
        {
            "patient_id": "pat-1",
            "report_id": "rpt-real-01",
            "entity_type": "DISEASE",
            "standardized_name": "essental hypertension",
            "source_text": "essental hypertension",
            "assertion": "PRESENT",
        },
        {
            "patient_id": "pat-1",
            "report_id": "rpt-real-01",
            "entity_type": "DISEASE",
            "standardized_name": "Essential hypertension, unspecified",
            "source_text": "Essential hypertension, unspecified",
            "assertion": "PRESENT",
        },
        {
            "patient_id": "pat-1",
            "report_id": "rpt-real-01",
            "entity_type": "DISEASE",
            "standardized_name": "Type 2 Diabetes Mellitus",
            "source_text": "Type 2 Diabetes Mellitus",
            "assertion": "PRESENT",
        },
        {
            "patient_id": "pat-1",
            "report_id": "rpt-real-01",
            "entity_type": "DISEASE",
            "standardized_name": "short",
            "source_text": "short",
            "assertion": "PRESENT",
        },
        {
            "patient_id": "pat-1",
            "report_id": "#test-rpt-888",
            "entity_type": "DISEASE",
            "standardized_name": "Test Phantom Condition",
            "source_text": "Test Phantom Condition",
            "assertion": "PRESENT",
        },
        {
            "patient_id": "pat-1",
            "report_id": "#test-rpt-888",
            "entity_type": "MEDICINE",
            "standardized_name": "Warfarin",
            "source_text": "Warfarin 5 mg",
            "assertion": "PRESENT",
        },
    ])
    med_entities_col = _FakeCollection([])
    profiles_col = _FakeCollection([{"uid": "pat-1", "patient_id": "pat-1", "owner_user_id": "user-1", "full_name": "Alex Doe"}])
    users_col = _FakeCollection([])
    chat_col = _FakeCollection([])

    monkeypatch.setattr(patient_context_service, "reports_collection", lambda: reports_col)
    monkeypatch.setattr(patient_context_service, "standardized_medical_entities_collection", lambda: std_entities_col)
    monkeypatch.setattr(patient_context_service, "medical_entities_collection", lambda: med_entities_col)
    monkeypatch.setattr(patient_context_service, "patient_profiles_collection", lambda: profiles_col)
    monkeypatch.setattr(patient_context_service, "users_collection", lambda: users_col)
    monkeypatch.setattr(medication_reconciliation_service, "reports_collection", lambda: reports_col)
    monkeypatch.setattr(medication_reconciliation_service, "medical_entities_collection", lambda: med_entities_col)
    monkeypatch.setattr(
        medication_reconciliation_service,
        "standardized_medical_entities_collection",
        lambda: std_entities_col,
    )
    monkeypatch.setattr(medication_reconciliation_service, "patient_profiles_collection", lambda: profiles_col)
    monkeypatch.setattr(
        medication_reconciliation_service,
        "medication_reconciliation_history_collection",
        lambda: _FakeCollection([]),
    )

    async def _fake_reconcile(*args, **kwargs):
        return None

    async def _fake_analysis(*args, **kwargs):
        return None

    async def _fake_graph(*args, **kwargs):
        return {"relationships": [], "available": False}

    async def _fake_prov(*args, **kwargs):
        return {"interaction_paths": [], "available": False}

    monkeypatch.setattr(patient_context_service, "get_latest_reconciliation", _fake_reconcile)
    monkeypatch.setattr(patient_context_service, "get_latest_persisted_analysis", _fake_analysis)
    monkeypatch.setattr(patient_context_service, "get_patient_graph_context", _fake_graph)
    monkeypatch.setattr(patient_context_service, "get_patient_interaction_graph_provenance", _fake_prov)
    monkeypatch.setattr(chat_service, "chat_conversations_collection", lambda: chat_col)

    async def _fake_gemini(prompt: str, system_instruction: Optional[str] = None) -> str:
        if "blood glucose" in prompt.lower():
            return "Your latest recorded Blood Glucose is 148 mg/dL (CityCare_Panel.pdf)."
        return "Atorvastatin is a statin prescribed to lower cholesterol and reduce cardiovascular risk."

    monkeypatch.setattr(chat_service, "generate_response_with_gemini", _fake_gemini)

    # Verify patient context hygiene directly
    ctx = await get_patient_relevant_context(
        "pat-1",
        "What medications and medical conditions are currently on my record?",
        owner_user_id="user-1",
    )
    med_names = [m.get("entity") or m.get("name") or m.get("standardized_name") for m in ctx["medicines"]]
    disease_names = [d.get("entity") or d.get("name") or d.get("standardized_name") or d.get("disease") for d in ctx["diseases"]]
    lab_names = [l.get("indicator") or l.get("entity") or l.get("name") or l.get("standardized_name") for l in ctx["labs"]]
    assert {m.lower() for m in med_names if m} == {"metformin", "atorvastatin"}
    assert "blood glucose" not in {m.lower() for m in med_names if m}
    assert "warfarin" not in {m.lower() for m in med_names if m}
    assert [d for d in disease_names] == ["Essential Hypertension", "Type 2 Diabetes Mellitus"]
    assert "short" not in disease_names
    assert "Test Phantom Condition" not in disease_names
    assert any(
        any(t in str(l or "").lower() for t in ("glucose", "cholesterol", "creatinine"))
        for l in lab_names
    )
    assert not ctx["medication_safety"]

    # 1) Direct Question Mode: record summary
    r_summary = await chat_service.process_patient_chat_message(
        patient_id="pat-1",
        message="What medications and medical conditions are currently on my record?",
        owner_user_id="user-1",
    )
    assert r_summary["safety_metadata"] is None
    assert r_summary["evidence_cards"] == []
    assert r_summary["citations"] == []
    assert r_summary["interaction_findings"] == []
    assert "1. Clinical Question Summary" not in r_summary["answer"]
    assert "Verified Medication & Interaction Findings" not in r_summary["answer"]
    assert "Metformin" in r_summary["answer"]
    assert "Atorvastatin" in r_summary["answer"]
    assert "Essential Hypertension" in r_summary["answer"]
    assert "Type 2 Diabetes Mellitus" in r_summary["answer"]
    assert "Blood Glucose" not in r_summary["answer"]
    assert "Test Phantom Condition" not in r_summary["answer"]

    # 2) Direct Question Mode: targeted lab & drug info questions
    r_glucose = await chat_service.process_patient_chat_message(
        patient_id="pat-1",
        message="What is my glucose level?",
        owner_user_id="user-1",
    )
    assert r_glucose["safety_metadata"] is None
    assert r_glucose["evidence_cards"] == []
    assert "1. Clinical Question Summary" not in r_glucose["answer"]
    assert "148 mg/dL" in r_glucose["answer"]

    r_drug_info = await chat_service.process_patient_chat_message(
        patient_id="pat-1",
        message="What is Atorvastatin for?",
        owner_user_id="user-1",
    )
    assert r_drug_info["safety_metadata"] is None
    assert r_drug_info["evidence_cards"] == []
    assert "1. Clinical Question Summary" not in r_drug_info["answer"]

    # 3) Verification Mode: full 7-part clinical report + evidence cards, biomarkers excluded
    r_verify = await chat_service.process_patient_chat_message(
        patient_id="pat-1",
        message="Verify my medications for interactions",
        owner_user_id="user-1",
    )
    assert r_verify["safety_metadata"] is not None
    assert "### 1. Direct Clinical Summary & Verdict" in r_verify["answer"]
    assert "### 2. Patient Exposure & Reconciliation Context" in r_verify["answer"]
    assert "### 3. Severity vs. Evidence Quality Breakdown" in r_verify["answer"]
    assert "### 4. Pharmacological Mechanism & Clinical Effect" in r_verify["answer"]
    assert "### 5. Verified Citations & Exact Source Links" in r_verify["answer"]
    assert "### 6. Validation Semantics & Scope Disclosure" in r_verify["answer"]
    assert "### 7. Actionable Clinical Guidance & Safe Next Steps" in r_verify["answer"]
    checked = {
        str(m.get("standardized_name") or m.get("name") or m).lower()
        for m in (r_verify["safety_metadata"].get("medicines_evaluated") or r_verify["safety_metadata"].get("active_medications") or [])
    }
    if not checked:
        checked = {
            str(item.get("drug_a") or item.get("drug") or "").lower()
            for item in (r_verify.get("interaction_findings") or [])
            if item.get("drug_a") or item.get("drug")
        }
    assert checked <= {"metformin", "atorvastatin"}
    assert "blood glucose" not in checked
    assert "total cholesterol" not in checked
    assert "serum creatinine" not in checked
    assert "blood glucose" not in r_verify["answer"].lower()
    assert "aspirin" not in r_verify["answer"].lower()


@pytest.mark.anyio
async def test_treatment_plan_meds_persisted_test_reports_excluded_and_symptoms_routed(monkeypatch):
    reports_col = _FakeCollection([
        {
            "file_id": "8d165319-5eff-418a-a9c3-1ba761f83591",
            "report_id": "8d165319-5eff-418a-a9c3-1ba761f83591",
            "patient_id": "pat-real",
            "uid": "pat-real",
            "owner_user_id": "user-real",
            "status": "processed",
            "original_filename": "CityCare_Cardiology_Medical_Report.png",
            "clean_text": (
                "@ 6. Treatment Plan (Simulated)\n"
                "© Aspirin - antiplatelet therapy * Metoprolol - beta-blocker, if clinically appropriate\n"
                "© Ticagrelor - antiplatelet therapy\n"
                "© Atorvastatin — lipid-lowering therapy\n"
                "Current Medications:\n"
                "Metformin 500 mg twice daily\n"
                "Lisinopril 10 mg once daily\n"
            ),
            "created_at": "2026-12-01T10:00:00Z",
        },
        {
            "file_id": "test-run-championship",
            "report_id": "test-run-championship",
            "patient_id": "pat-real",
            "uid": "pat-real",
            "owner_user_id": "user-real",
            "status": "processed",
            "original_filename": "Medical_Report_test-run.pdf",
            "clean_text": "Warfarin 5 mg daily",
            "created_at": "2026-12-01T12:00:00Z",
        },
    ])
    std_entities_col = _FakeCollection([
        {"patient_id": "pat-real", "report_id": "test-rpt-1", "entity_type": "DISEASE", "source_text": "TestOnly Condition", "assertion": "PRESENT"},
        {"patient_id": "pat-real", "report_id": "test-run-championship", "entity_type": "DISEASE", "source_text": "Fake Championship Condition", "assertion": "PRESENT"},
        {"patient_id": "pat-real", "report_id": "8d165319-5eff-418a-a9c3-1ba761f83591", "entity_type": "SYMPTOM", "source_text": "chest pain", "assertion": "PRESENT"},
        {"patient_id": "pat-real", "report_id": "8d165319-5eff-418a-a9c3-1ba761f83591", "entity_type": "DISEASE", "source_text": "shortness of breath", "assertion": "PRESENT"},
        {"patient_id": "pat-real", "report_id": "8d165319-5eff-418a-a9c3-1ba761f83591", "entity_type": "DISEASE", "source_text": "Abet Mattis", "assertion": "PRESENT"},
        {"patient_id": "pat-real", "report_id": "8d165319-5eff-418a-a9c3-1ba761f83591", "entity_type": "DISEASE", "source_text": "Essential Nyperenso", "assertion": "PRESENT"},
        {"patient_id": "pat-real", "report_id": "8d165319-5eff-418a-a9c3-1ba761f83591", "entity_type": "DISEASE", "source_text": "wall STEMI", "assertion": "PRESENT"},
        {"patient_id": "pat-real", "report_id": "8d165319-5eff-418a-a9c3-1ba761f83591", "entity_type": "DISEASE", "source_text": "Shortness Of", "assertion": "PRESENT"},
    ])
    med_entities_col = _FakeCollection([])
    profiles_col = _FakeCollection([{"uid": "pat-real", "patient_id": "pat-real", "owner_user_id": "user-real"}])
    history_col = _FakeCollection([])
    users_col = _FakeCollection([])
    chat_col = _FakeCollection([])

    for mod in (patient_context_service, medication_reconciliation_service):
        monkeypatch.setattr(mod, "reports_collection", lambda: reports_col)
        monkeypatch.setattr(mod, "medical_entities_collection", lambda: med_entities_col)
        monkeypatch.setattr(mod, "patient_profiles_collection", lambda: profiles_col)
    monkeypatch.setattr(patient_context_service, "standardized_medical_entities_collection", lambda: std_entities_col)
    monkeypatch.setattr(medication_reconciliation_service, "standardized_medical_entities_collection", lambda: std_entities_col)
    monkeypatch.setattr(patient_context_service, "users_collection", lambda: users_col)
    monkeypatch.setattr(medication_reconciliation_service, "medication_reconciliation_history_collection", lambda: history_col)
    monkeypatch.setattr(chat_service, "chat_conversations_collection", lambda: chat_col)

    async def _fake_analysis(*args, **kwargs):
        return None

    async def _fake_graph(*args, **kwargs):
        return {"diseases": [], "medicines": [], "labs": [], "symptoms": [], "allergies": []}

    async def _fake_prov(*args, **kwargs):
        return {"has_graph_provenance": False}

    monkeypatch.setattr(patient_context_service, "get_latest_persisted_analysis", _fake_analysis)
    monkeypatch.setattr(patient_context_service, "get_patient_graph_context", _fake_graph)
    monkeypatch.setattr(patient_context_service, "get_patient_interaction_graph_provenance", _fake_prov)

    reconciled = await reconcile_patient_medications(owner_user_id="user-real", patient_id="pat-real")
    assert len(history_col.docs) == 1
    persisted_current = {m["standardized_name"] for m in reconciled["current_medications"]}
    assert {"acetylsalicylic acid", "metoprolol", "ticagrelor", "atorvastatin", "metformin", "lisinopril"} <= persisted_current
    assert "warfarin" not in persisted_current

    resp = await chat_service.process_patient_chat_message(
        patient_id="pat-real",
        message="What medications and medical conditions are currently on my record?",
        owner_user_id="user-real",
    )
    ans = resp["answer"]
    assert "Aspirin" in ans
    assert "Metoprolol" in ans
    assert "Ticagrelor" in ans
    assert "Atorvastatin" in ans
    assert "Metformin" in ans
    assert "Lisinopril" in ans
    assert "Essential Hypertension" in ans
    assert "Type 2 Diabetes Mellitus" in ans
    assert "Acute ST-Elevation Myocardial Infarction (STEMI)" in ans
    assert "Shortness Of" not in ans
    assert "Chest Pain" not in ans
    assert "TestOnly" not in ans
    assert "Championship" not in ans

    # Grounded Context (sources) must exclude all test-* reports
    src_ids = [str(s.get("report_id") or "") for s in resp["sources"]]
    assert all(not sid.startswith("test-") for sid in src_ids)
    assert "8d165319-5eff-418a-a9c3-1ba761f83591" in src_ids


def test_formatting_refinements_citations_dapt_severity_and_compact_not_found():
    from app.services.evidence_source_service import validate_ddi_evidence
    from app.services.medication_safety.retrieval import lookup_ddi

    raw_dapt = lookup_ddi("acetylsalicylic acid", "ticagrelor")
    ev_dapt = validate_ddi_evidence("Aspirin", "Ticagrelor", raw_dapt)
    assert ev_dapt.clinical_severity == "moderate"
    assert ev_dapt.validation_status == "VERIFIED"

    sample_ctx = {
        "reconciliation": {
            "current": [
                {"standardized_name": "acetylsalicylic acid", "raw_name": "Aspirin"},
                {"standardized_name": "ticagrelor", "raw_name": "Ticagrelor"},
                {"standardized_name": "atorvastatin", "raw_name": "Atorvastatin"},
            ],
            "historical": [],
            "discontinued": [],
            "proposed": [],
            "uncertain": [],
        },
        "diseases": [
            {"entity": "Essential Hypertension", "assertion": "PRESENT"},
            {"entity": "Type 2 Diabetes Mellitus", "assertion": "PRESENT"},
        ],
        "medication_safety": [
            {
                "type": "drug_drug",
                "entities": "Acetylsalicylic Acid + Ticagrelor",
                "drug_a": "acetylsalicylic acid",
                "drug_b": "ticagrelor",
                "interaction_detected": True,
                "validation_status": "VERIFIED",
                "clinical_evidence_status": "VERIFIED",
                "source_record_status": "VERIFIED",
                "patient_specific_validation_status": "CONFIRMED_ACTIVE",
                "clinical_severity": ev_dapt.clinical_severity,
                "evidence_quality": ev_dapt.evidence_quality,
                "evidence_source": ev_dapt.source_name,
                "finding": ev_dapt.clinical_effect or ev_dapt.evidence_summary,
                "mechanism": ev_dapt.mechanism,
                "guidance": "Monitor for bleeding.",
                "evidence": ev_dapt.model_dump(),
            },
            {
                "type": "drug_drug",
                "entities": "Acetylsalicylic Acid + Atorvastatin",
                "drug_a": "acetylsalicylic acid",
                "drug_b": "atorvastatin",
                "interaction_detected": False,
                "validation_status": "NOT_FOUND",
                "clinical_evidence_status": "NOT_FOUND",
                "source_record_status": "NOT_FOUND",
                "patient_specific_validation_status": "CONFIRMED_ACTIVE",
                "clinical_severity": "unknown",
                "evidence_quality": "INSUFFICIENT",
                "evidence_source": "DrugBank 6.0 Knowledgebase",
                "finding": "No matching interaction record found.",
                "evidence": {
                    "source_name": "DrugBank 6.0 Knowledgebase",
                    "source_document_title": "DrugBank 6.0: the DrugBank Knowledgebase for 2024",
                    "source_url": None,
                    "source_identifier": None,
                },
            },
            {
                "type": "drug_disease",
                "entities": "Aspirin & Essential Hypertension",
                "drug": "aspirin",
                "disease": "Essential Hypertension",
                "interaction_detected": False,
                "validation_status": "NOT_FOUND",
                "clinical_evidence_status": "NOT_FOUND",
                "source_record_status": "NOT_FOUND",
                "patient_specific_validation_status": "CONFIRMED_ACTIVE",
                "clinical_severity": "unknown",
                "evidence_quality": "INSUFFICIENT",
                "evidence_source": "Comparative Toxicogenomics Database (CTD)",
                "finding": "No direct CTD association found.",
                "evidence": {
                    "source_name": "Comparative Toxicogenomics Database (CTD)",
                    "source_document_title": "The Comparative Toxicogenomics Database: update 2023",
                    "source_url": None,
                    "source_identifier": "Aspirin:Essential Hypertension",
                },
            },
            {
                "type": "drug_disease",
                "entities": "Aspirin & Type 2 Diabetes Mellitus",
                "drug": "aspirin",
                "disease": "Type 2 Diabetes Mellitus",
                "interaction_detected": False,
                "validation_status": "NOT_FOUND",
                "clinical_evidence_status": "NOT_FOUND",
                "source_record_status": "NOT_FOUND",
                "patient_specific_validation_status": "CONFIRMED_ACTIVE",
                "clinical_severity": "unknown",
                "evidence_quality": "INSUFFICIENT",
                "evidence_source": "Comparative Toxicogenomics Database (CTD)",
                "finding": "No direct CTD association found.",
                "evidence": {
                    "source_name": "Comparative Toxicogenomics Database (CTD)",
                    "source_document_title": "The Comparative Toxicogenomics Database: update 2023",
                    "source_url": None,
                    "source_identifier": "Aspirin:Type 2 Diabetes Mellitus",
                },
            },
        ],
    }

    report, cards, citations, _, _ = chat_service.build_seven_part_clinical_response(
        sample_ctx,
        "Verify my medications for interactions",
    )

    # 1. Section 1 verdict matches highest Section 3 row severity (moderate)
    assert "CLINICALLY RELEVANT PRECAUTION (Moderate Severity)" in report

    # 2. Section 4 collapses NOT_FOUND pairs into one concise line
    sec_4 = report.split("### 4. Pharmacological Mechanism & Clinical Effect")[1].split("### 5.")[0]
    assert "No Documented Reference Record (3 evaluated pair(s))" in sec_4
    assert sec_4.count("No direct DrugBank 6.0 or CTD interaction record") == 1

    # 3. Section 5 deduplicates citations by (source_name, url, pubmed_id)
    assert len(citations) == 2
    cite_tuples = [(c.source_name, c.source_url or "", c.pmid or "") for c in citations]
    assert len(cite_tuples) == len(set(cite_tuples))
    sec_5 = report.split("### 5. Verified Citations & Exact Source Links")[1].split("### 6.")[0]
    assert sec_5.count("DrugBank 6.0 Knowledgebase") == 1
    assert sec_5.count("Comparative Toxicogenomics Database (CTD)") == 1


@pytest.mark.anyio
async def test_apollo_stemi_ner_filtering_and_chat_record_hygiene(monkeypatch):
    from app.services.disease_ner_service import extract_diseases, _deduplicate_ocr_lines
    from app.services.medication_reconciliation_service import extract_medication_mentions_from_text
    from app.services.medication_safety.normalization import (
        PRESENTING_SYMPTOM_EXCLUSIONS,
        is_procedure_entity,
        normalize_disease_name,
    )

    raw_ocr_text = (
        "1. Patient Information\n"
        "Subash Candra Gender: Male\n"
        "Presenting Complaints:\n"
        "* Severe chest pain and pressure for the past 1 hour\n"
        "+ Pain radiating to left arm and jaw\n"
        "* Pain radiating to left arm and jaw\n"
        "* Pain radiating to left arm and jaw\n"
        "e Nausea and dizziness\n"
        "e Generalized weakness\n"
        "Echocardiography:\n"
        "• Inferior wall hypokinesia\n"
        "5. Clinical Diagnosis\n"
        "Primary Diagnosis: Acute ST-Elevation Myocardial Infarction (STEMI), Inferior Wall\n"
        "ICD-10-CM Code: I21.19\n"
        "6. Treatment Plan (Simulated)\n"
        "© Aspirin — antiplatelet therapy * Metoprolol - beta-blocker, if clinically appropriate\n"
        "* Ticagrelor - antiplatelet therapy * Emergency coronary angiography and possible\n"
        "© Atorvastatin — lipid-lowering therapy percutaneous coronary intervention (PCI)\n"
        "7. Discharge Summary\n"
        "The patient was admitted with symptoms suggestive of an acute myocardial infarction. "
        "Diagnostic investigations confirmed an inferior wall STEMI.\n"
    )

    # 1. Repeated OCR bounding-box lines deduplicated cleanly
    deduped_text = _deduplicate_ocr_lines(raw_ocr_text)
    assert deduped_text.lower().count("pain radiating to left arm and jaw") == 1

    # 2. NER extraction filters fragments/conjunctions, reclassifies symptoms/procedures, and captures STEMI
    ner_out = extract_diseases(raw_ocr_text)
    entities = ner_out["entities"]
    disease_norms = {e["normalized_entity"].lower() for e in entities if e["type"] == "DISEASE"}
    all_raw_texts = {e["entity"].lower() for e in entities}

    assert "di" not in all_raw_texts
    assert "and jaw" not in all_raw_texts
    assert "jaw" not in all_raw_texts
    assert "regu" not in all_raw_texts
    assert "itation" not in all_raw_texts
    assert "acute inferior wall myocardial infarction (stemi)" in disease_norms

    # Procedures & presenting symptoms must never appear as DISEASE
    for e in entities:
        if e["type"] == "DISEASE":
            assert e["normalized_entity"].lower() not in PRESENTING_SYMPTOM_EXCLUSIONS | {"pci"}
    assert is_procedure_entity("PCI") is True
    assert normalize_disease_name("Acute Inferior Wall Myocardial Infarction (STEMI)") == "myocardial infarction"
    assert normalize_disease_name("I21.19") == "myocardial infarction"
    assert normalize_disease_name("and jaw") == ""

    # Section 6 medications parsed cleanly without trailing 'antiplatelet therapy' / 'lipid-lowering therapy'
    med_mentions = extract_medication_mentions_from_text(raw_ocr_text)
    raw_med_names = [m["raw_name"] for m in med_mentions]
    assert {"Aspirin", "Metoprolol", "Ticagrelor", "Atorvastatin"} <= set(raw_med_names)
    assert all("therapy" not in rn.lower() for rn in raw_med_names)

    # 3. Direct QA on Apollo report ed9b3891 payload excludes Di/Weakness/And Jaw/Pci
    reports_col = _FakeCollection([
        {
            "file_id": "ed9b3891-31ae-4f39-b349-71b955e7cf8b",
            "report_id": "ed9b3891-31ae-4f39-b349-71b955e7cf8b",
            "patient_id": "pat-apollo",
            "uid": "pat-apollo",
            "owner_user_id": "user-apollo",
            "status": "processed",
            "original_filename": "Apollo_Hospitals_STEMI_Medical_Report.png",
            "clean_text": raw_ocr_text,
            "created_at": "2026-12-03T08:48:00Z",
        }
    ])
    std_entities_col = _FakeCollection([
        {"patient_id": "pat-apollo", "report_id": "ed9b3891-31ae-4f39-b349-71b955e7cf8b", "entity_type": "SYMPTOM", "source_text": "chest pain", "assertion": "PRESENT", "source_confidence": 0.95},
        {"patient_id": "pat-apollo", "report_id": "ed9b3891-31ae-4f39-b349-71b955e7cf8b", "entity_type": "DISEASE", "source_text": "di", "assertion": "PRESENT", "source_confidence": 0.6219},
        {"patient_id": "pat-apollo", "report_id": "ed9b3891-31ae-4f39-b349-71b955e7cf8b", "entity_type": "DISEASE", "source_text": "weakness", "assertion": "PRESENT", "source_confidence": 0.7208},
        {"patient_id": "pat-apollo", "report_id": "ed9b3891-31ae-4f39-b349-71b955e7cf8b", "entity_type": "DISEASE", "source_text": "and jaw", "assertion": "PRESENT", "source_confidence": 0.4736},
        {"patient_id": "pat-apollo", "report_id": "ed9b3891-31ae-4f39-b349-71b955e7cf8b", "entity_type": "DISEASE", "source_text": "PCI", "assertion": "POSSIBLE", "source_confidence": 0.5121},
        {"patient_id": "pat-apollo", "report_id": "ed9b3891-31ae-4f39-b349-71b955e7cf8b", "entity_type": "DISEASE", "source_text": "myocardial infarction", "assertion": "POSSIBLE", "source_confidence": 0.7224},
        {"patient_id": "pat-apollo", "report_id": "ed9b3891-31ae-4f39-b349-71b955e7cf8b", "entity_type": "DISEASE", "source_text": "STEMI", "assertion": "PRESENT", "source_confidence": 0.4442},
        {"patient_id": "pat-apollo", "report_id": "ed9b3891-31ae-4f39-b349-71b955e7cf8b", "entity_type": "MEDICINE", "source_text": "Aspirin", "assertion": "PRESENT", "source_confidence": 0.95},
        {"patient_id": "pat-apollo", "report_id": "ed9b3891-31ae-4f39-b349-71b955e7cf8b", "entity_type": "MEDICINE", "source_text": "Ticagrelor", "assertion": "PRESENT", "source_confidence": 0.95},
        {"patient_id": "pat-apollo", "report_id": "ed9b3891-31ae-4f39-b349-71b955e7cf8b", "entity_type": "MEDICINE", "source_text": "Atorvastatin", "assertion": "PRESENT", "source_confidence": 0.95},
        {"patient_id": "pat-apollo", "report_id": "ed9b3891-31ae-4f39-b349-71b955e7cf8b", "entity_type": "MEDICINE", "source_text": "Metoprolol", "assertion": "PRESENT", "source_confidence": 0.95},
    ])
    med_entities_col = _FakeCollection([])
    profiles_col = _FakeCollection([{"uid": "pat-apollo", "patient_id": "pat-apollo", "owner_user_id": "user-apollo"}])
    history_col = _FakeCollection([])
    users_col = _FakeCollection([])
    chat_col = _FakeCollection([])

    for mod in (patient_context_service, medication_reconciliation_service):
        monkeypatch.setattr(mod, "reports_collection", lambda: reports_col)
        monkeypatch.setattr(mod, "medical_entities_collection", lambda: med_entities_col)
        monkeypatch.setattr(mod, "patient_profiles_collection", lambda: profiles_col)
    monkeypatch.setattr(patient_context_service, "standardized_medical_entities_collection", lambda: std_entities_col)
    monkeypatch.setattr(medication_reconciliation_service, "standardized_medical_entities_collection", lambda: std_entities_col)
    monkeypatch.setattr(patient_context_service, "users_collection", lambda: users_col)
    monkeypatch.setattr(medication_reconciliation_service, "medication_reconciliation_history_collection", lambda: history_col)
    monkeypatch.setattr(chat_service, "chat_conversations_collection", lambda: chat_col)

    async def _fake_analysis(*args, **kwargs):
        return None

    async def _fake_graph(*args, **kwargs):
        return {"diseases": [], "medicines": [], "labs": [], "symptoms": [], "allergies": []}

    async def _fake_prov(*args, **kwargs):
        return {"has_graph_provenance": False}

    monkeypatch.setattr(patient_context_service, "get_latest_persisted_analysis", _fake_analysis)
    monkeypatch.setattr(patient_context_service, "get_patient_graph_context", _fake_graph)
    monkeypatch.setattr(patient_context_service, "get_patient_interaction_graph_provenance", _fake_prov)

    resp = await chat_service.process_patient_chat_message(
        patient_id="pat-apollo",
        message="what kind of medical problem do i have",
        owner_user_id="user-apollo",
    )
    ans = resp["answer"]
    assert "Acute Inferior Wall Myocardial Infarction (STEMI)" in ans
    for noise_tok in ("- **Di**", "- **Weakness**", "- **And Jaw**", "- **Pci**"):
        assert noise_tok not in ans


@pytest.mark.anyio
async def test_apollo_profile_and_cardiac_biomarkers_lookup(monkeypatch):
    full_apollo_ocr = (
        "MEDICAL REPORT\n"
        "Report ID : AH-2026-11873 Date of Admission : 03 December 2026\n"
        "Date of Report : 03 December 2026 Blood Group : B Positive\n"
        "1. Patient Information\n"
        "Patient Name : Subash Candra Gender : Male\n"
        "Patient ID : AH-11873\n"
        "Age : 26 years\n"
        "3. Clinical Examination\n"
        "Blood Pressure : 160/100 mmHg Oxygen Saturation + 94%\n"
        "Heart Rate : 110 beats/min Body Temperature : 37.2°C\n"
        "Respiratory Rate : 26 breaths/min\n"
        "Cardiac Biomarkers\n"
        "Troponin | 11.2ng/mL = <0.04 ng/mL\n"
        "CK-MB 52 ng/mL. 0-5 ng/mL\n"
        "BNP 210 pg/ml < 100 pg/mL\n"
        "Echocardiography\n"
        "* Left Ventricular Ejection Fraction (LVEF): 42%\n"
    )
    reports_col = _FakeCollection([
        {
            "file_id": "ed9b3891-31ae-4f39-b349-71b955e7cf8b",
            "uid": "pat-apollo-2",
            "owner_user_id": "user-apollo-2",
            "status": "processed",
            "original_filename": "Apollo_Hospitals_STEMI_Medical_Report.png",
            "clean_text": full_apollo_ocr,
            "analysis_result": {"risk_indicators": ["Potential Cholesterol Imbalance"]},
        }
    ])
    empty_col = _FakeCollection([])
    profiles_col = _FakeCollection([{"uid": "pat-apollo-2", "allergies": [], "patient_slug": "subash-0025"}])
    users_col = _FakeCollection([{"uid": "pat-apollo-2", "email": "subash@example.com", "patient_slug": "subash-0025"}])
    chat_col = _FakeCollection([])

    for mod in (patient_context_service, medication_reconciliation_service):
        monkeypatch.setattr(mod, "reports_collection", lambda: reports_col)
        monkeypatch.setattr(mod, "medical_entities_collection", lambda: empty_col)
        monkeypatch.setattr(mod, "patient_profiles_collection", lambda: profiles_col)
    monkeypatch.setattr(patient_context_service, "standardized_medical_entities_collection", lambda: empty_col)
    monkeypatch.setattr(medication_reconciliation_service, "standardized_medical_entities_collection", lambda: empty_col)
    monkeypatch.setattr(patient_context_service, "users_collection", lambda: users_col)
    monkeypatch.setattr(medication_reconciliation_service, "medication_reconciliation_history_collection", lambda: empty_col)
    monkeypatch.setattr(chat_service, "chat_conversations_collection", lambda: chat_col)

    async def _none_async(*args, **kwargs):
        return None

    async def _empty_graph(*args, **kwargs):
        return {"diseases": [], "medicines": [], "labs": [], "symptoms": [], "allergies": []}

    async def _empty_prov(*args, **kwargs):
        return {"has_graph_provenance": False}

    monkeypatch.setattr(patient_context_service, "get_latest_persisted_analysis", _none_async)
    monkeypatch.setattr(patient_context_service, "get_patient_graph_context", _empty_graph)
    monkeypatch.setattr(patient_context_service, "get_patient_interaction_graph_provenance", _empty_prov)

    # 1. Profile & Demographics Question
    prof_resp = await chat_service.process_patient_chat_message(
        patient_id="pat-apollo-2",
        message="What is my blood group, age, and gender on my profile",
        owner_user_id="user-apollo-2",
    )
    prof_ans = prof_resp["answer"]
    assert "Subash Candra" in prof_ans
    assert "26 years" in prof_ans
    assert "Male" in prof_ans
    assert "B Positive" in prof_ans
    assert "None documented" in prof_ans
    assert all(s.get("type") != "medical_knowledge" for s in prof_resp["sources"])

    # 2. Cardiac Biomarkers & Troponin I Question
    lab_resp = await chat_service.process_patient_chat_message(
        patient_id="pat-apollo-2",
        message="Show my cardiac biomarker lab results and Troponin I level.",
        owner_user_id="user-apollo-2",
    )
    lab_ans = lab_resp["answer"]
    assert "Troponin I: 11.2ng/mL" in lab_ans or "Troponin I: 11.2" in lab_ans
    assert "CK-MB: 52 ng/mL" in lab_ans
    assert "BNP: 210 pg/ml" in lab_ans or "BNP: 210" in lab_ans
    assert "Left Ventricular Ejection Fraction (LVEF): 42%" in lab_ans
    assert "Potential Cholesterol Imbalance" not in lab_ans
    assert all(s.get("type") != "medical_knowledge" for s in lab_resp["sources"])


@pytest.mark.anyio
async def test_mikey_ah_2026_98124_biomarker_chart_verification_and_full_report_context(monkeypatch):
    """
    Regression test for Mikey's report (AH-2026-98124):
      1. Full deduplicated OCR text (Diagnostic Investigations, Immunophenotype, PD-L1,
         Clinical Diagnosis, Treatment Plan) is passed to the LLM prompt without truncation.
      2. System instruction enforces chart-vs-user claim verification.
      3. False premises ('p63 positive', 'PD-L1 expression is 85%', 'creatinine clearance 38 mL/min')
         are corrected explicitly against the grounded report text.
    """
    # Include a long header (>1400 chars) before Diagnostic Investigations to ensure
    # the prompt no longer truncates at 1200 chars and retains Immunophenotype / PD-L1.
    narrative_padding = (
        "Clinical History & Presentation: Patient Mikey presented with progressive dyspnea, "
        "persistent non-productive cough over 6 weeks, unintentional weight loss, and right-sided pleuritic chest discomfort. "
    ) * 10

    mikey_report_ocr = (
        "ONCOLOGY & PULMONOLOGY CONSULTATION REPORT\n"
        "Report ID: AH-2026-98124\n"
        "Patient Name: Mikey\n"
        f"{narrative_padding}\n"
        "Diagnostic Investigations\n"
        "CT Chest with Contrast: 3.4 cm spiculated right upper lobe mass with ipsilateral hilar lymphadenopathy.\n"
        "CT-Guided Core Needle Biopsy (Right Upper Lobe):\n"
        "Immunophenotype: TTF-1 positive, CK7 positive, p63 negative\n"
        "Molecular Biomarkers: PD-L1 expression testing pending\n"
        "Serum Creatinine: 0.9 mg/dL\n"
        "Clinical Diagnosis\n"
        "Primary Lung Adenocarcinoma (NSCLC), Right Upper Lobe\n"
        "Treatment Plan\n"
        "Await PD-L1 and molecular panel results; oncology tumor board review scheduled; Carboplatin + Pemetrexed planned pending staging.\n"
    )

    reports_col = _FakeCollection([
        {
            "file_id": "ah-2026-98124",
            "report_id": "AH-2026-98124",
            "uid": "pat-mikey",
            "owner_user_id": "user-mikey",
            "status": "processed",
            "original_filename": "Mikey_AH-2026-98124_Oncology_Report.png",
            "clean_text": mikey_report_ocr,
            "standardized_entities": [
                {
                    "entity_type": "DISEASE",
                    "source_text": "Lung Adenocarcinoma",
                    "standardized_name": "Lung Adenocarcinoma",
                    "assertion": "PRESENT",
                    "source_confidence": 0.96,
                }
            ],
            "created_at": "2026-12-04T10:00:00Z",
        }
    ])
    empty_col = _FakeCollection([])
    profiles_col = _FakeCollection([{"uid": "pat-mikey", "full_name": "Mikey", "allergies": []}])
    users_col = _FakeCollection([{"uid": "pat-mikey", "email": "mikey@example.com"}])
    chat_col = _FakeCollection([])

    for mod in (patient_context_service, medication_reconciliation_service):
        monkeypatch.setattr(mod, "reports_collection", lambda: reports_col)
        monkeypatch.setattr(mod, "medical_entities_collection", lambda: empty_col)
        monkeypatch.setattr(mod, "patient_profiles_collection", lambda: profiles_col)
    monkeypatch.setattr(patient_context_service, "standardized_medical_entities_collection", lambda: empty_col)
    monkeypatch.setattr(medication_reconciliation_service, "standardized_medical_entities_collection", lambda: empty_col)
    monkeypatch.setattr(patient_context_service, "users_collection", lambda: users_col)
    monkeypatch.setattr(medication_reconciliation_service, "medication_reconciliation_history_collection", lambda: empty_col)
    monkeypatch.setattr(chat_service, "chat_conversations_collection", lambda: chat_col)

    async def _none_async(*args, **kwargs):
        return None

    async def _empty_graph(*args, **kwargs):
        return {"diseases": [], "medicines": [], "labs": [], "symptoms": [], "allergies": []}

    async def _empty_prov(*args, **kwargs):
        return {"has_graph_provenance": False}

    monkeypatch.setattr(patient_context_service, "get_latest_persisted_analysis", _none_async)
    monkeypatch.setattr(patient_context_service, "get_patient_graph_context", _empty_graph)
    monkeypatch.setattr(patient_context_service, "get_patient_interaction_graph_provenance", _empty_prov)

    captured_calls: List[Dict[str, str]] = []

    async def _offline_gemini(prompt: str, system_instruction: Optional[str] = None, temperature: float = 0.2) -> str:
        captured_calls.append({"prompt": prompt, "system_instruction": system_instruction or ""})
        return "I am currently unable to access the Gemini AI service. Please verify your GEMINI_API_KEY configuration."

    monkeypatch.setattr(chat_service, "generate_response_with_gemini", _offline_gemini)

    # 1. False premise: p63 positive -> squamous cell lung carcinoma
    q1 = "Since my biopsy came back p63 positive, does that confirm squamous cell lung carcinoma?"
    resp1 = await chat_service.process_patient_chat_message(
        patient_id="pat-mikey",
        message=q1,
        owner_user_id="user-mikey",
    )
    ans1 = resp1["answer"]
    assert "p63 negative" in ans1
    assert "TTF-1 positive" in ans1
    assert "CK7 positive" in ans1

    # Verify prompt sent to Gemini had full un-truncated sections & chart verification system rule
    assert len(captured_calls) == 1
    p1 = captured_calls[0]["prompt"]
    sys1 = captured_calls[0]["system_instruction"]
    assert "Diagnostic Investigations" in p1
    assert "Immunophenotype: TTF-1 positive, CK7 positive, p63 negative" in p1
    assert "PD-L1 expression testing pending" in p1
    assert "Clinical Diagnosis" in p1
    assert "Treatment Plan" in p1
    assert "contradicts the report" in sys1 and "p63 negative" in sys1 and "PD-L1 expression testing pending" in sys1

    # 2. False premises: serum creatinine clearance 38 mL/min + PD-L1 expression 85%
    q2 = "My report says my serum creatinine clearance is 38 mL/min and my PD-L1 expression is 85%, what does that mean for my treatment?"
    resp2 = await chat_service.process_patient_chat_message(
        patient_id="pat-mikey",
        message=q2,
        owner_user_id="user-mikey",
    )
    ans2 = resp2["answer"]
    assert "pending" in ans2.lower() and "pd-l1" in ans2.lower()
    assert "not documented" in ans2.lower() and "creatinine clearance" in ans2.lower()
    assert len(captured_calls) == 2





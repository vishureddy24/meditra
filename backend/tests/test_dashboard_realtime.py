import sys
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.services import dashboard_service


class _FakeCursor:
    def __init__(self, docs):
        self._docs = list(docs)

    def sort(self, *_args, **_kwargs):
        return self

    def skip(self, n):
        self._docs = self._docs[n:]
        return self

    def limit(self, n):
        self._docs = self._docs[:n]
        return self

    async def to_list(self, length=100):
        return self._docs[:length]

    def __aiter__(self):
        self._iter = iter(self._docs)
        return self

    async def __anext__(self):
        try:
            return next(self._iter)
        except StopIteration:
            raise StopAsyncIteration


def _make_collection(find_docs=None, find_one_doc=None):
    col = MagicMock()
    col.find = MagicMock(return_value=_FakeCursor(find_docs or []))
    col.find_one = AsyncMock(return_value=find_one_doc)
    col.insert_one = AsyncMock(return_value=None)
    return col


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_empty_user_dashboard_has_zero_hardcoded_clinical_data():
    """A new user with zero reports must see clean empty states, never dummy diabetes/HTN data."""
    uid = "empty_user_001"
    user_doc = {
        "uid": uid,
        "email": "new@example.com",
        "display_name": "New Patient",
        "role": "patient",
        "is_active": True,
        "created_at": datetime.now(timezone.utc),
        "last_login_at": datetime.now(timezone.utc),
    }
    profile_doc = {
        "uid": uid,
        "full_name": "New Patient",
        "age": None,
        "gender": None,
        "blood_group": None,
        "allergies": [],
        "chronic_conditions": [],
        "emergency_contact": None,
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    }

    with (
        patch.object(dashboard_service, "users_collection", return_value=_make_collection(find_one_doc=user_doc)),
        patch.object(dashboard_service, "patient_profiles_collection", return_value=_make_collection(find_one_doc=profile_doc)),
        patch.object(dashboard_service, "reports_collection", return_value=_make_collection(find_docs=[])),
        patch.object(dashboard_service, "standardized_medical_entities_collection", return_value=_make_collection(find_docs=[])),
        patch.object(dashboard_service, "medical_entities_collection", return_value=_make_collection(find_docs=[])),
        patch.object(dashboard_service, "medicine_reminders_collection", return_value=_make_collection(find_docs=[])),
        patch.object(dashboard_service, "appointments_collection", return_value=_make_collection(find_docs=[])),
        patch.object(dashboard_service, "get_latest_reconciliation", new=AsyncMock(return_value=None)),
        patch.object(dashboard_service, "get_patient_graph_context", new=AsyncMock(return_value={})),
        patch.object(dashboard_service, "get_patient_interaction_graph_provenance", new=AsyncMock(return_value={})),
    ):
        full = await dashboard_service.get_full_dashboard_data(uid)
        assert full.conditions == []
        assert full.medications == []
        assert full.medication_safety.drug_drug == []
        assert full.medication_safety.drug_disease == []
        assert full.medication_safety.drug_food == []
        assert full.clinical_recommendations is None
        assert full.lab_results == []
        assert full.reminders == []

        kg = await dashboard_service.get_patient_knowledge_graph(uid)
        assert kg.total_nodes == 1
        assert kg.total_edges == 0
        assert kg.nodes[0].details["age"] is None
        assert kg.nodes[0].details["blood_group"] is None


@pytest.mark.anyio
async def test_apollo_stemi_user_dashboard_derives_real_cardiology_data():
    """Cardiology user must see STEMI condition, Aspirin/Ticagrelor/Atorvastatin/Metoprolol, Troponin/CK-MB/BNP/LVEF, zero diabetes dummies."""
    uid = "subhash_stemi_uid"
    now = datetime(2026, 12, 3, 8, 46, 42, tzinfo=timezone.utc)
    apollo_text = (
        "Patient Name : Subash Candra   Gender : Male   Age : 26 years   Blood Group : B Positive\n"
        "Blood Pressure : 160/100 mmHg   Oxygen Saturation : 94%\n"
        "Heart Rate : 110 beats/min   Body Temperature : 37.2°C\n"
        "Respiratory Rate : 26 breaths/min\n"
        "Troponin I 11.2ng/mL <0.04 ng/mL\n"
        "CK-MB 52 ng/mL 0-5 ng/mL\n"
        "BNP 210 pg/mL < 100 pg/mL\n"
        "Left Ventricular Ejection Fraction (LVEF): 42%\n"
        "ICD-10-CM Code: |21.19 — ST elevation (STEMI) myocardial infarction\n"
        "© Aspirin — antiplatelet therapy * Metoprolol - beta-blocker, if clinically appropriate\n"
        "* Ticagrelor - antiplatelet therapy * Emergency coronary angiography\n"
        "© Atorvastatin — lipid-lowering therapy percutaneous coronary intervention (PCI)\n"
        "Dr. Meera Krishnan, MD, DM (Cardiology)\n"
    )
    report_doc = {
        "file_id": "ed9b3891-31ae-4f39-b349-71b955e7cf8b",
        "uid": uid,
        "original_filename": "Apollo_Hospitals_STEMI_Medical_Report.png",
        "status": "processed",
        "clean_text": apollo_text,
        "disease_entities": [
            {
                "text": "confirmed an inferior wall STEMI",
                "normalized_entity": "Acute Inferior Wall Myocardial Infarction (STEMI)",
                "assertion": "PRESENT",
                "confidence": 0.96,
                "entity_type": "DISEASE",
            },
            {
                "text": "Severe chest pain",
                "normalized_entity": "Chest pain",
                "assertion": "PRESENT",
                "confidence": 0.95,
                "entity_type": "SYMPTOM",
            },
        ],
        "standardized_entities": [],
        "created_at": now,
        "updated_at": now,
    }
    recon_doc = {
        "current_medications": [
            {"raw_name": "Aspirin", "standardized_name": "acetylsalicylic acid", "status": "CURRENTLY_PRESCRIBED", "report_id": report_doc["file_id"], "observation_date": now},
            {"raw_name": "Ticagrelor", "standardized_name": "ticagrelor", "status": "CURRENTLY_PRESCRIBED", "report_id": report_doc["file_id"], "observation_date": now},
            {"raw_name": "Atorvastatin", "standardized_name": "atorvastatin", "status": "CURRENTLY_PRESCRIBED", "report_id": report_doc["file_id"], "observation_date": now},
            {"raw_name": "Metoprolol", "standardized_name": "metoprolol", "status": "CURRENTLY_PRESCRIBED", "report_id": report_doc["file_id"], "observation_date": now},
        ],
        "historical_medications": [],
        "discontinued_medications": [],
        "proposed_medications": [],
        "uncertain_medications": [],
    }
    user_doc = {"uid": uid, "email": "subhash@example.com", "display_name": "subhash", "role": "patient", "is_active": True, "created_at": now, "last_login_at": now}
    profile_doc = {"uid": uid, "full_name": None, "age": None, "gender": None, "blood_group": None, "allergies": [], "chronic_conditions": [], "created_at": now, "updated_at": now}

    with (
        patch.object(dashboard_service, "users_collection", return_value=_make_collection(find_one_doc=user_doc)),
        patch.object(dashboard_service, "patient_profiles_collection", return_value=_make_collection(find_one_doc=profile_doc)),
        patch.object(dashboard_service, "reports_collection", return_value=_make_collection(find_docs=[report_doc])),
        patch.object(dashboard_service, "standardized_medical_entities_collection", return_value=_make_collection(find_docs=[])),
        patch.object(dashboard_service, "medical_entities_collection", return_value=_make_collection(find_docs=[])),
        patch.object(dashboard_service, "medicine_reminders_collection", return_value=_make_collection(find_docs=[])),
        patch.object(dashboard_service, "appointments_collection", return_value=_make_collection(find_docs=[])),
        patch.object(dashboard_service, "get_latest_reconciliation", new=AsyncMock(return_value=recon_doc)),
        patch.object(dashboard_service, "get_patient_graph_context", new=AsyncMock(return_value={})),
        patch.object(dashboard_service, "get_patient_interaction_graph_provenance", new=AsyncMock(return_value={})),
    ):
        full = await dashboard_service.get_full_dashboard_data(uid)

        cond_names = [c.name for c in full.conditions]
        assert cond_names == ["Acute Inferior Wall Myocardial Infarction (STEMI)"]
        assert full.conditions[0].icd_code == "I21.19"
        assert "Chest pain" not in cond_names

        med_names = {m.name for m in full.medications}
        assert med_names == {"Aspirin", "Ticagrelor", "Atorvastatin", "Metoprolol"}
        assert "Metformin HCl" not in med_names
        assert all(m.prescribed_by == "Dr. Meera Krishnan" for m in full.medications)

        freq_by_med = {m.name: m.frequency for m in full.medications}
        assert freq_by_med["Aspirin"] == "Antiplatelet therapy"
        assert freq_by_med["Ticagrelor"] == "Antiplatelet therapy"
        assert freq_by_med["Atorvastatin"] == "Lipid-lowering therapy"
        assert "Beta-blocker" in freq_by_med["Metoprolol"]

        labs_by_name = {l.name: l for l in full.lab_results}
        assert labs_by_name["Troponin I"].latest_value == 11.2
        assert labs_by_name["Troponin I"].status == "critical"
        assert labs_by_name["CK-MB"].latest_value == 52.0
        assert labs_by_name["BNP"].latest_value == 210.0
        assert labs_by_name["Left Ventricular Ejection Fraction (LVEF)"].latest_value == 42.0
        assert labs_by_name["Systolic Blood Pressure"].latest_value == 160.0
        assert labs_by_name["Diastolic Blood Pressure"].latest_value == 100.0
        assert "Fasting Blood Glucose" not in labs_by_name

        assert len(full.medication_safety.drug_drug) >= 1
        assert full.clinical_recommendations is not None
        assert full.clinical_recommendations.overall_risk == "critical"
        assert "Dr. Meera Krishnan" in " ".join(full.clinical_recommendations.consult_doctor)

        kg = await dashboard_service.get_patient_knowledge_graph(uid)
        pat_node = next(n for n in kg.nodes if n.category == "patient")
        assert pat_node.details["age"] == 26
        assert pat_node.details["blood_group"] == "B Positive"
        ev_names = [n.name for n in kg.nodes if n.category == "evidence"]
        assert not any("29437119" in e or "31548234" in e for e in ev_names)

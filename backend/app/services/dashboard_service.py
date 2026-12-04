from datetime import datetime, timedelta, timezone
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from pymongo import DESCENDING

from app.database import (
    appointments_collection,
    features_collection,
    medical_entities_collection,
    medicine_reminders_collection,
    notifications_collection,
    patient_profiles_collection,
    reports_collection,
    standardized_medical_entities_collection,
    users_collection,
)
from app.database.neo4j_connection import (
    get_patient_graph_context,
    get_patient_interaction_graph_provenance,
)
from app.models import PatientProfileModel, ReportModel, UserModel
from app.schemas.dashboard import (
    ClinicalRecommendationsResponse,
    DashboardHealthSummary,
    DashboardReportItem,
    DashboardResponse,
    DashboardStats,
    DashboardUser,
    DashboardUserProfile,
    DiseaseInteractionItem,
    DrugInteractionItem,
    FeatureItem,
    FoodInteractionItem,
    FullDashboardResponse,
    GraphEdgeItem,
    GraphNodeItem,
    KnowledgeGraphResponse,
    LabDataPointItem,
    LabResultItem,
    MedicalConditionItem,
    MedicationItem,
    MedicationSafetyResponse,
    NotificationItem,
    ReminderItem,
)
from app.services.medication_reconciliation_service import (
    get_latest_reconciliation,
    reconcile_patient_medications,
)
from app.services.medication_safety.normalization import (
    canonicalize_condition_name,
    get_known_drugs_set,
    is_lab_biomarker,
    is_ocr_noise_condition,
    is_procedure_entity,
    is_symptom_entity,
    is_test_report_record,
    is_valid_pharmaceutical_medication,
    normalize_drug_name,
)
from app.services.medication_safety.safety_engine import get_safety_engine
from app.services.patient_context_service import _extract_profile_from_report_text

logger = logging.getLogger(__name__)


# Structured lab & vital extraction specs:
# (display_name, unit, normal_min, normal_max, analysis_labs_key, regex_pattern)
_LAB_METRIC_SPECS: List[Tuple[str, str, float, float, Optional[str], str]] = [
    (
        "Troponin I",
        "ng/mL",
        0.0,
        0.04,
        None,
        r"\bTroponin\s*(?:I|\||l|1)\s*[:\-]?\s*([0-9]+(?:\.[0-9]+)?)\s*(?:ng/m[lL]|pg/m[lL]|ug/L)?",
    ),
    (
        "CK-MB",
        "ng/mL",
        0.0,
        5.0,
        None,
        r"\bCK[\-\s]?MB\s*[:\-]?\s*([0-9]+(?:\.[0-9]+)?)\s*(?:ng/m[lL]|U/L|IU/L)?",
    ),
    (
        "BNP",
        "pg/mL",
        0.0,
        100.0,
        None,
        r"\b(?:NT[\-\s]?pro)?BNP\s*[:\-]?\s*([0-9]+(?:\.[0-9]+)?)\s*(?:pg/m[lL]|ng/L)?",
    ),
    (
        "Left Ventricular Ejection Fraction (LVEF)",
        "%",
        55.0,
        70.0,
        None,
        r"\b(?:Left Ventricular Ejection Fraction\s*\(LVEF\)|LVEF)\s*[:\-]?\s*([0-9]+(?:\.[0-9]+)?)\s*%",
    ),
    (
        "Heart Rate",
        "bpm",
        60.0,
        100.0,
        None,
        r"\bHeart Rate\s*[:\-]?\s*([0-9]{2,3})\s*(?:beats/min|bpm|/min)?",
    ),
    (
        "Oxygen Saturation (SpO2)",
        "%",
        95.0,
        100.0,
        None,
        r"\b(?:Oxygen Saturation|SpO2)\s*[:\-\+]?\s*([0-9]{2,3})\s*%",
    ),
    (
        "Respiratory Rate",
        "breaths/min",
        12.0,
        20.0,
        None,
        r"\bRespiratory Rate\s*[:\-]?\s*([0-9]{1,2})\s*(?:breaths/min|/min)?",
    ),
    (
        "Body Temperature",
        "°C",
        36.1,
        37.2,
        None,
        r"\bBody Temperature\s*[:\-]?\s*([0-9]{2,3}(?:\.[0-9]+)?)\s*(?:°?\s*C|deg\s*C)?",
    ),
    (
        "Fasting Blood Glucose",
        "mg/dL",
        70.0,
        100.0,
        "glucose",
        r"\b(?:Fasting\s+(?:Blood\s+|Plasma\s+)?Glucose|Blood\s+Glucose|Glucose)\s*[:\-]?\s*([0-9]{2,3}(?:\.[0-9]+)?)\s*(?:mg/d[lL]|mmol/L)?",
    ),
    (
        "Total Cholesterol",
        "mg/dL",
        120.0,
        200.0,
        "cholesterol",
        r"\b(?:Total\s+(?:Serum\s+)?Cholesterol|Cholesterol)\s*[:\-]?\s*([0-9]{2,3}(?:\.[0-9]+)?)\s*(?:mg/d[lL])?",
    ),
    (
        "LDL Cholesterol",
        "mg/dL",
        0.0,
        100.0,
        None,
        r"\bLDL(?:\s+Cholesterol)?\s*[:\-]?\s*([0-9]{2,3}(?:\.[0-9]+)?)\s*(?:mg/d[lL])?",
    ),
    (
        "HDL Cholesterol",
        "mg/dL",
        40.0,
        80.0,
        None,
        r"\bHDL(?:\s+Cholesterol)?\s*[:\-]?\s*([0-9]{2,3}(?:\.[0-9]+)?)\s*(?:mg/d[lL])?",
    ),
    (
        "Hemoglobin (Hb)",
        "g/dL",
        12.0,
        17.5,
        "hemoglobin",
        r"\b(?:Hemoglobin|Haemoglobin|Hb)\s*[:\-]?\s*([0-9]{1,2}(?:\.[0-9]+)?)\s*(?:g/d[lL])?",
    ),
    (
        "Serum Creatinine",
        "mg/dL",
        0.7,
        1.3,
        None,
        r"\b(?:Serum\s+)?Creatinine\s*[:\-]?\s*([0-9]+(?:\.[0-9]+)?)\s*(?:mg/d[lL])?",
    ),
    (
        "Glycated Hemoglobin (HbA1c)",
        "%",
        4.0,
        5.7,
        None,
        r"\b(?:HbA1c|Glycated Hemoglobin)\s*[:\-]?\s*([0-9]{1,2}(?:\.[0-9]+)?)\s*%",
    ),
    (
        "White Blood Cells (WBC)",
        "K/µL",
        4.0,
        11.0,
        None,
        r"\b(?:White Blood Cells|WBC(?:\s+Count)?)\s*[:\-]?\s*([0-9]+(?:\.[0-9]+)?)",
    ),
    (
        "Red Blood Cells (RBC)",
        "M/µL",
        4.2,
        5.9,
        None,
        r"\b(?:Red Blood Cells|RBC(?:\s+Count)?)\s*[:\-]?\s*([0-9]+(?:\.[0-9]+)?)",
    ),
    (
        "Platelets",
        "K/µL",
        150.0,
        450.0,
        None,
        r"\b(?:Platelets|Platelet\s+Count)\s*[:\-]?\s*([0-9]{2,3}(?:\.[0-9]+)?)",
    ),
]

_HIGH_RISK_CONDITION_TERMS = (
    "myocardial infarction",
    "stemi",
    "nstemi",
    "acute coronary",
    "heart failure",
    "stroke",
    "sepsis",
    "pulmonary embolism",
    "renal failure",
)

_MODERATE_HIGH_CONDITION_TERMS = (
    "hypertension",
    "diabetes",
    "chronic kidney",
    "coronary artery",
    "arrhythmia",
    "atrial fibrillation",
    "copd",
)


def _parse_int_age(age_val: Any) -> Optional[int]:
    if age_val is None:
        return None
    if isinstance(age_val, int):
        return age_val
    m = re.search(r"\d{1,3}", str(age_val))
    return int(m.group(0)) if m else None


def _format_iso_date(val: Any) -> str:
    if isinstance(val, datetime):
        return val.strftime("%Y-%m-%d")
    if isinstance(val, str) and len(val) >= 10:
        return val[:10]
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _extract_report_prescriber(clean_text: str) -> Optional[str]:
    """Extracts the signing physician or hospital clinician name from OCR text."""
    if not clean_text:
        return None
    m = re.search(
        r"\b(Dr\.?\s+[A-Z][A-Za-z.']+(?:\s+[A-Z][A-Za-z.']+){0,2})(?=\s*(?:,|\n|$|MD|DM|MBBS|MS|Consultant|Cardiolog|Physician))",
        clean_text,
    )
    if m:
        return re.sub(r"\s+", " ", m.group(1)).strip(" ,.")
    return None


def _extract_report_icd_code(clean_text: str) -> Optional[str]:
    """Extracts explicit ICD-10 / ICD-11 diagnostic codes documented in report text."""
    if not clean_text:
        return None
    m = re.search(
        r"\bICD[- ]?(?:10|11)(?:[- ]CM)?\s*(?:Code)?\s*[:\-]?\s*([A-Z|l]\d{2}(?:\.\d+)?)\b",
        clean_text,
        re.IGNORECASE,
    )
    if not m:
        return None
    code = m.group(1)
    if code[0] in ("|", "l", "L"):
        code = "I" + code[1:]
    return code.upper()


def _extract_med_line_context(clean_text: str, med_name: str) -> Tuple[str, str]:
    """Extracts real dosage and regimen/therapy notes from the source report text for a medication."""
    if not clean_text or not med_name:
        return "Per clinical report", "As prescribed"

    target = med_name.lower()
    for raw_line in clean_text.splitlines():
        if target not in raw_line.lower():
            continue
        # Isolate the medication segment starting at med_name up to column separator/bullet
        idx = raw_line.lower().find(target)
        segment = raw_line[idx:]
        segment = re.split(r"\s{2,}|\s*[•\*©]\s*|\s+(?:Emergency|percutaneous)\b", segment, maxsplit=1)[0]
        dose_m = re.search(r"\b(\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|iu|units))\b", segment, re.IGNORECASE)
        freq_m = re.search(
            r"\b(once\s+daily|twice\s+daily|thrice\s+daily|every\s+\d+\s+hours|at\s+bedtime|morning|evening|od|bd|tds|hs|prn|as\s+needed)\b",
            segment,
            re.IGNORECASE,
        )
        role_m = re.search(r"[–—-]\s*([A-Za-z0-9 ,\-/()]+)", segment)
        dosage = dose_m.group(1) if dose_m else "Per clinical report"
        if freq_m:
            frequency = freq_m.group(1).capitalize()
        elif role_m:
            role_txt = re.sub(r"\s+", " ", role_m.group(1)).strip(" .")
            frequency = role_txt[:1].upper() + role_txt[1:] if role_txt else "As prescribed"
        else:
            frequency = "As prescribed"
        return dosage, frequency

    return "Per clinical report", "As prescribed"


def _compute_report_entity_counts(report_doc: Dict[str, Any], known_drugs: set) -> Tuple[int, int]:
    """Counts unique verified medications and clinical conditions for a single report document."""
    meds = set()
    conditions = set()

    for ent in (report_doc.get("standardized_entities") or []) + (report_doc.get("disease_entities") or []):
        if not isinstance(ent, dict):
            continue
        raw = str(ent.get("normalized_text") or ent.get("normalized_entity") or ent.get("source_text") or ent.get("text") or ent.get("entity") or "").strip()
        if not raw:
            continue
        ent_type = str(ent.get("entity_type") or ent.get("type") or "DISEASE").upper().strip()
        assertion = str(ent.get("assertion") or "PRESENT").upper().strip()
        conf = ent.get("source_confidence") if ent.get("source_confidence") is not None else ent.get("confidence")

        if ent_type in ("MEDICINE", "MEDICATION", "DRUG", "PRESCRIPTION"):
            if is_valid_pharmaceutical_medication(raw, ent_type):
                meds.add((normalize_drug_name(raw) or raw).lower())
        elif ent_type in ("DISEASE", "CONDITION", "DISORDER", "DIAGNOSIS"):
            if (
                assertion in ("PRESENT", "CONFIRMED")
                and not is_lab_biomarker(raw, ent_type)
                and not is_symptom_entity(raw, ent_type)
                and not is_procedure_entity(raw, ent_type)
                and not is_ocr_noise_condition(raw, confidence=conf, assertion=assertion)
            ):
                conditions.add(canonicalize_condition_name(raw).lower())

    clean_text = str(report_doc.get("clean_text") or report_doc.get("raw_text") or "")
    if clean_text:
        for line in clean_text.splitlines():
            low = line.lower()
            for drug in known_drugs:
                if len(drug) >= 5 and re.search(rf"\b{re.escape(drug)}\b", low):
                    if is_valid_pharmaceutical_medication(drug, "MEDICATION"):
                        meds.add(drug)

    return len(meds), len(conditions)


async def _fetch_user_reports(uid: str, processed_only: bool = False) -> List[Dict[str, Any]]:
    """Fetches non-test reports owned by uid ordered chronologically ascending."""
    query: Dict[str, Any] = {"$or": [{"uid": uid}, {"owner_user_id": uid}]}
    if processed_only:
        query["status"] = {"$in": ["processed", "completed"]}

    cursor = reports_collection().find(query).sort("created_at", 1)
    raw_docs = await cursor.to_list(length=100)
    return [doc for doc in raw_docs if not is_test_report_record(doc)]


def _enrich_profile_from_reports(
    profile: PatientProfileModel, reports: List[Dict[str, Any]]
) -> PatientProfileModel:
    """Fills missing demographic profile attributes non-destructively from latest report OCR text."""
    for rep in reversed(reports):
        clean_text = rep.get("clean_text") or rep.get("raw_text") or ""
        if not clean_text:
            continue
        parsed = _extract_profile_from_report_text(clean_text)
        if not parsed:
            continue
        if (not profile.full_name or profile.full_name == "Patient") and parsed.get("full_name"):
            profile.full_name = parsed["full_name"]
        if profile.age is None and parsed.get("age"):
            profile.age = _parse_int_age(parsed["age"])
        if not profile.gender and parsed.get("gender"):
            profile.gender = parsed["gender"]
        if not profile.blood_group and parsed.get("blood_group"):
            profile.blood_group = parsed["blood_group"]
    return profile


async def _get_user(uid: str) -> UserModel:
    doc = await users_collection().find_one({"uid": uid})
    now = datetime.now(timezone.utc)
    if not doc:
        doc = {
            "uid": uid,
            "email": None,
            "role": "patient",
            "status": "active",
            "is_active": True,
            "created_at": now,
            "updated_at": now,
            "last_login_at": now,
        }
        await users_collection().insert_one(doc)
    try:
        return UserModel(**doc)
    except Exception as exc:
        logger.warning(f"Error validating UserModel for uid '{uid}': {exc}; using fallback")
        return UserModel(
            uid=uid,
            email=doc.get("email"),
            display_name=doc.get("display_name"),
            photo_url=doc.get("photo_url"),
            role=doc.get("role", "patient"),
            created_at=doc.get("created_at") or now,
            last_login_at=doc.get("last_login_at") or now,
        )


async def _get_profile(uid: str, user: Optional[UserModel] = None) -> PatientProfileModel:
    doc = await patient_profiles_collection().find_one({"uid": uid})
    now = datetime.now(timezone.utc)
    if not doc:
        default_name = getattr(user, "display_name", None) or "Patient"
        doc = {
            "uid": uid,
            "full_name": default_name,
            "age": None,
            "gender": None,
            "blood_group": None,
            "allergies": [],
            "chronic_conditions": [],
            "emergency_contact": None,
            "created_at": now,
            "updated_at": now,
        }
        await patient_profiles_collection().insert_one(doc)
    try:
        return PatientProfileModel(**doc)
    except Exception as exc:
        logger.warning(f"Error validating PatientProfileModel for uid '{uid}': {exc}; using fallback")
        return PatientProfileModel(
            uid=uid,
            full_name=doc.get("full_name"),
            age=doc.get("age"),
            gender=doc.get("gender"),
            blood_group=doc.get("blood_group"),
            allergies=doc.get("allergies") or [],
            chronic_conditions=doc.get("chronic_conditions") or [],
            emergency_contact=doc.get("emergency_contact"),
            created_at=doc.get("created_at") or now,
            updated_at=doc.get("updated_at") or now,
        )


async def _get_recent_reports(uid: str, limit: int = 5) -> List[Tuple[ReportModel, int, int]]:
    fetch_limit = max(limit * 3, limit)
    cursor = (
        reports_collection()
        .find({"$or": [{"uid": uid}, {"owner_user_id": uid}]})
        .sort("created_at", DESCENDING)
        .limit(fetch_limit)
    )
    raw_docs = await cursor.to_list(length=fetch_limit)
    docs = [doc for doc in raw_docs if not is_test_report_record(doc)][:limit]
    known_drugs = get_known_drugs_set()
    results: List[Tuple[ReportModel, int, int]] = []
    now = datetime.now(timezone.utc)

    for doc in docs:
        med_count, cond_count = _compute_report_entity_counts(doc, known_drugs)
        analysis = doc.get("analysis_result") if isinstance(doc.get("analysis_result"), dict) else {}
        h_score = analysis.get("health_score")
        try:
            model = ReportModel(**doc)
        except Exception as exc:
            logger.warning(f"Error validating ReportModel for doc {doc.get('_id')}: {exc}; applying fallback")
            model = ReportModel(
                file_id=str(doc.get("file_id") or doc.get("_id")),
                uid=uid,
                original_filename=doc.get("original_filename") or "report.pdf",
                stored_filename=doc.get("stored_filename") or "",
                file_path=doc.get("file_path") or "",
                mime_type=doc.get("mime_type") or "application/pdf",
                file_size=doc.get("file_size") or 0,
                status=doc.get("status") or "uploaded",
                stage=doc.get("stage") or "uploaded",
                progress=doc.get("progress") or 0,
                created_at=doc.get("created_at") or now,
                updated_at=doc.get("updated_at") or now,
            )
        if not model.analysis_result and h_score is not None:
            model.analysis_result = {"health_score": h_score}
        results.append((model, med_count, cond_count))
    return results


async def _get_report_stats(uid: str) -> DashboardStats:
    now = datetime.now(timezone.utc)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    reports = await _fetch_user_reports(uid, processed_only=False)
    total_reports = len(reports)
    reports_this_month = sum(
        1
        for r in reports
        if isinstance(r.get("created_at"), datetime)
        and (
            r["created_at"].replace(tzinfo=timezone.utc)
            if r["created_at"].tzinfo is None
            else r["created_at"]
        )
        >= month_start
    )
    processing_reports = sum(
        1 for r in reports if (r.get("status") or "") in ("pending", "processing")
    )

    health_score = None
    for r in reversed(reports):
        analysis = r.get("analysis_result")
        if isinstance(analysis, dict) and analysis.get("health_score") is not None:
            health_score = analysis.get("health_score")
            break

    return DashboardStats(
        total_reports=total_reports,
        reports_this_month=reports_this_month,
        processing_reports=processing_reports,
        health_score=health_score,
    )


async def _get_health_summary(uid: str) -> DashboardHealthSummary:
    reports = await _fetch_user_reports(uid, processed_only=True)
    for r in reversed(reports):
        analysis = r.get("analysis_result")
        if isinstance(analysis, dict) and analysis:
            return DashboardHealthSummary(
                available=True,
                health_score=analysis.get("health_score"),
                risk_indicators=analysis.get("risk_indicators", []),
                latest_summary=analysis.get("summary"),
                recommendations=analysis.get("recommendations", []),
                source_report_id=r.get("file_id"),
            )
    return DashboardHealthSummary(available=False)


async def _get_notifications(uid: str) -> List[NotificationItem]:
    cursor = (
        notifications_collection()
        .find({"uid": uid})
        .sort("created_at", DESCENDING)
        .limit(5)
    )
    docs = await cursor.to_list(length=5)
    return [
        NotificationItem(
            id=str(doc.get("_id")),
            title=doc.get("title", "Notification"),
            message=doc.get("message", ""),
            category=doc.get("category"),
            read=doc.get("read", False),
            created_at=doc.get("created_at"),
        )
        for doc in docs
    ]


async def _get_features(uid: str) -> List[FeatureItem]:
    cursor = (
        features_collection()
        .find({"uid": uid})
        .sort("created_at", DESCENDING)
        .limit(5)
    )
    docs = await cursor.to_list(length=5)
    return [
        FeatureItem(
            id=str(doc.get("_id")),
            title=doc.get("title", "Feature"),
            description=doc.get("description", ""),
            status=doc.get("status"),
            created_at=doc.get("created_at"),
        )
        for doc in docs
    ]


async def get_dashboard_data(uid: str) -> DashboardResponse:
    user = await _get_user(uid)
    profile = await _get_profile(uid, user)
    processed_reports = await _fetch_user_reports(uid, processed_only=True)
    profile = _enrich_profile_from_reports(profile, processed_reports)
    stats = await _get_report_stats(uid)
    recent_tuples = await _get_recent_reports(uid)
    health_summary = await _get_health_summary(uid)
    notifications = await _get_notifications(uid)
    features = await _get_features(uid)

    dashboard_user = DashboardUser(
        uid=user.uid,
        email=user.email,
        phone_number=user.phone_number,
        display_name=user.display_name or (profile.full_name if profile and profile.full_name != "Patient" else None),
        photo_url=user.photo_url,
        email_verified=user.email_verified,
        provider=user.provider,
        is_active=getattr(user, "is_active", getattr(user, "status", "active") == "active"),
        created_at=user.created_at,
        last_login_at=user.last_login_at,
        profile=DashboardUserProfile(
            full_name=profile.full_name,
            age=profile.age,
            gender=profile.gender,
            blood_group=profile.blood_group,
            allergies=profile.allergies,
            chronic_conditions=profile.chronic_conditions,
            emergency_contact=profile.emergency_contact,
            created_at=profile.created_at,
            updated_at=profile.updated_at,
        )
        if profile
        else None,
    )

    return DashboardResponse(
        user=dashboard_user,
        stats=stats,
        recent_reports=[
            DashboardReportItem(
                file_id=report.file_id,
                original_filename=report.original_filename or "report.pdf",
                mime_type=report.mime_type or "application/pdf",
                file_size=report.file_size or 0,
                status=report.status or "uploaded",
                medication_count=med_count,
                condition_count=cond_count,
                health_score=(
                    report.analysis_result.get("health_score")
                    if isinstance(report.analysis_result, dict)
                    else None
                ),
                created_at=report.created_at,
                updated_at=report.updated_at,
            )
            for report, med_count, cond_count in recent_tuples
        ],
        health_summary=health_summary,
        notifications=notifications,
        features=features,
    )


def _infer_condition_severity(name: str) -> str:
    low = name.lower()
    if any(k in low for k in _HIGH_RISK_CONDITION_TERMS):
        return "critical" if ("stemi" in low or "myocardial infarction" in low) else "high"
    if any(k in low for k in _MODERATE_HIGH_CONDITION_TERMS):
        return "high"
    return "moderate"


async def _collect_real_conditions(
    uid: str, processed_reports: List[Dict[str, Any]], profile: PatientProfileModel
) -> List[MedicalConditionItem]:
    """Collects verified medical conditions exclusively from this user's reports, entities, and profile."""
    conditions_by_key: Dict[str, MedicalConditionItem] = {}

    def _register(raw_name: str, ent_type: str, assertion: str, conf: Any, icd: Optional[str], date_str: Optional[str]) -> None:
        if not raw_name:
            return
        if assertion.upper() not in ("PRESENT", "CONFIRMED", ""):
            return
        if ent_type.upper() not in ("DISEASE", "CONDITION", "DISORDER", "DIAGNOSIS", ""):
            return
        if (
            is_lab_biomarker(raw_name, ent_type)
            or is_symptom_entity(raw_name, ent_type)
            or is_procedure_entity(raw_name, ent_type)
            or is_ocr_noise_condition(raw_name, confidence=conf, assertion=assertion)
        ):
            return
        canonical = canonicalize_condition_name(raw_name)
        key = canonical.lower()
        existing = conditions_by_key.get(key)
        if existing:
            if not existing.icd_code and icd:
                existing.icd_code = icd
            return
        conditions_by_key[key] = MedicalConditionItem(
            name=canonical,
            icd_code=icd,
            severity=_infer_condition_severity(canonical),
            diagnosed_at=date_str,
        )

    # 1. Entities stored directly on processed reports
    for rep in processed_reports:
        clean_text = rep.get("clean_text") or rep.get("raw_text") or ""
        rep_icd = _extract_report_icd_code(clean_text)
        rep_date = _format_iso_date(rep.get("created_at"))
        for ent in (rep.get("standardized_entities") or []) + (rep.get("disease_entities") or []):
            if not isinstance(ent, dict):
                continue
            raw = str(
                ent.get("normalized_text")
                or ent.get("normalized_entity")
                or ent.get("source_text")
                or ent.get("text")
                or ent.get("entity")
                or ""
            ).strip()
            ent_type = str(ent.get("entity_type") or ent.get("type") or "DISEASE")
            assertion = str(ent.get("assertion") or "PRESENT")
            conf = ent.get("source_confidence") if ent.get("source_confidence") is not None else ent.get("confidence")
            std_meta = ent.get("standardization") if isinstance(ent.get("standardization"), dict) else {}
            code = std_meta.get("code") or ent.get("icd_code") or rep_icd
            _register(raw, ent_type, assertion, conf, code, rep_date)

    # 2. Normalized entities collections scoped strictly to this uid
    try:
        std_cursor = standardized_medical_entities_collection().find(
            {"$or": [{"patient_id": uid}, {"owner_user_id": uid}]}
        )
        async for doc in std_cursor:
            if is_test_report_record(doc):
                continue
            raw = str(doc.get("normalized_text") or doc.get("source_text") or "").strip()
            std_meta = doc.get("standardization") if isinstance(doc.get("standardization"), dict) else {}
            _register(
                raw,
                str(doc.get("entity_type") or "DISEASE"),
                str(doc.get("assertion") or "PRESENT"),
                doc.get("source_confidence"),
                doc.get("code") or std_meta.get("code"),
                _format_iso_date(doc.get("created_at")),
            )

        ent_cursor = medical_entities_collection().find(
            {"$or": [{"patient_id": uid}, {"owner_user_id": uid}]}
        )
        async for doc in ent_cursor:
            if is_test_report_record(doc):
                continue
            for ent in doc.get("entities") or []:
                raw = str(ent.get("entity") or ent.get("source_text") or "").strip()
                _register(
                    raw,
                    str(ent.get("type") or ent.get("entity_type") or "DISEASE"),
                    str(ent.get("assertion") or "PRESENT"),
                    ent.get("confidence"),
                    None,
                    _format_iso_date(doc.get("created_at")),
                )
    except Exception as exc:
        logger.warning(f"Condition entity collection query failed for {uid}: {exc}")

    # 3. Patient profile self-documented chronic conditions
    for cond in profile.chronic_conditions or []:
        _register(str(cond), "DISEASE", "PRESENT", 1.0, None, None)

    return list(conditions_by_key.values())


async def _collect_real_medications(
    uid: str, processed_reports: List[Dict[str, Any]]
) -> Tuple[List[MedicationItem], Optional[str]]:
    """Collects verified active/reconciled medications for uid without any static defaults."""
    med_map: Dict[str, MedicationItem] = {}
    prescriber_by_report: Dict[str, Optional[str]] = {}
    clean_text_by_report: Dict[str, str] = {}
    latest_prescriber: Optional[str] = None

    for rep in processed_reports:
        fid = str(rep.get("file_id") or "")
        ct = str(rep.get("clean_text") or rep.get("raw_text") or "")
        clean_text_by_report[fid] = ct
        presc = _extract_report_prescriber(ct)
        prescriber_by_report[fid] = presc
        if presc:
            latest_prescriber = presc

    combined_text = "\n".join(clean_text_by_report.values())

    # 1. Try existing medication reconciliation history (or trigger reconciliation once if reports exist)
    recon = None
    try:
        recon = await get_latest_reconciliation(owner_user_id=uid, patient_id=uid)
        if not recon and processed_reports:
            recon = await reconcile_patient_medications(owner_user_id=uid, patient_id=uid)
    except Exception as exc:
        logger.warning(f"Medication reconciliation lookup failed for {uid}: {exc}")

    def _map_status(rec_status: str) -> str:
        s = (rec_status or "").upper()
        if s in ("CURRENTLY_PRESCRIBED", "PATIENT_REPORTED"):
            return "active"
        if s == "DISCONTINUED":
            return "discontinued"
        if s == "HISTORICAL":
            return "completed"
        return "paused"

    if recon:
        bucket_groups = [
            ("CURRENTLY_PRESCRIBED", recon.get("current_medications") or []),
            ("PROPOSED", recon.get("proposed_medications") or []),
            ("UNCERTAIN", recon.get("uncertain_medications") or []),
            ("DISCONTINUED", recon.get("discontinued_medications") or []),
            ("HISTORICAL", recon.get("historical_medications") or []),
        ]
        for fallback_status, records in bucket_groups:
            for med in records:
                raw_name = str(med.get("raw_name") or med.get("standardized_name") or "").strip()
                if not raw_name or is_lab_biomarker(raw_name) or not is_valid_pharmaceutical_medication(raw_name, rxnorm_code=med.get("rxnorm_code")):
                    continue
                norm_key = (normalize_drug_name(raw_name) or raw_name).lower()
                if norm_key in med_map:
                    continue

                rep_id = str(med.get("report_id") or "")
                rep_text = clean_text_by_report.get(rep_id) or combined_text
                parsed_dose, parsed_freq = _extract_med_line_context(rep_text, raw_name)
                dosage = med.get("strength") or parsed_dose
                frequency = med.get("frequency") or med.get("dose_and_frequency") or parsed_freq
                prescriber = prescriber_by_report.get(rep_id) or latest_prescriber or "Attending Physician"
                obs_date = med.get("observation_date")
                start_date = _format_iso_date(obs_date) if obs_date else None

                med_map[norm_key] = MedicationItem(
                    name=raw_name.title() if raw_name.islower() else raw_name,
                    dosage=str(dosage),
                    frequency=str(frequency),
                    status=_map_status(med.get("status") or fallback_status),
                    prescribed_by=prescriber,
                    start_date=start_date,
                )

    # 2. Fallback scan of NER entities on reports when reconciliation history is absent
    if not med_map:
        for rep in processed_reports:
            fid = str(rep.get("file_id") or "")
            rep_text = clean_text_by_report.get(fid) or ""
            rep_date = _format_iso_date(rep.get("created_at"))
            rep_presc = prescriber_by_report.get(fid) or latest_prescriber or "Attending Physician"
            for ent in (rep.get("standardized_entities") or []) + (rep.get("disease_entities") or []):
                if not isinstance(ent, dict):
                    continue
                raw_name = str(ent.get("source_text") or ent.get("text") or ent.get("normalized_text") or "").strip()
                ent_type = str(ent.get("entity_type") or ent.get("type") or "").upper()
                if ent_type not in ("MEDICINE", "MEDICATION", "DRUG", "PRESCRIPTION"):
                    continue
                if not raw_name or is_lab_biomarker(raw_name) or not is_valid_pharmaceutical_medication(raw_name, ent_type):
                    continue
                norm_key = (normalize_drug_name(raw_name) or raw_name).lower()
                if norm_key in med_map:
                    continue
                dosage, frequency = _extract_med_line_context(rep_text, raw_name)
                med_map[norm_key] = MedicationItem(
                    name=raw_name.title() if raw_name.islower() else raw_name,
                    dosage=dosage,
                    frequency=frequency,
                    status="active",
                    prescribed_by=rep_presc,
                    start_date=rep_date,
                )

    return list(med_map.values()), latest_prescriber


def _classify_lab_status(val: float, n_min: float, n_max: float, name: str) -> str:
    low_name = name.lower()
    if "troponin" in low_name and val > 1.0:
        return "critical"
    if "lvef" in low_name or "oxygen" in low_name or "spo2" in low_name:
        if val < n_min - 8:
            return "critical"
        if val < n_min:
            return "low"
        return "normal"
    if val < n_min:
        return "critical" if val < n_min * 0.7 else "low"
    if val > n_max:
        return "critical" if (n_max > 0 and val >= n_max * 2.0) else "high"
    return "normal"


def _collect_real_lab_results(processed_reports: List[Dict[str, Any]]) -> List[LabResultItem]:
    """Extracts chronological real lab & vital trends strictly from each user's processed reports."""
    series_map: Dict[str, Dict[str, Any]] = {}

    def _record_point(name: str, unit: str, n_min: float, n_max: float, date_str: str, val: float) -> None:
        entry = series_map.setdefault(
            name,
            {
                "name": name,
                "unit": unit,
                "normal_min": n_min,
                "normal_max": n_max,
                "points": [],
            },
        )
        # Avoid duplicate same-date duplicate overwrites unless distinct report; keep chronological order
        entry["points"].append(LabDataPointItem(date=date_str, value=round(val, 2)))

    for rep in processed_reports:
        date_str = _format_iso_date(rep.get("created_at"))
        clean_text = str(rep.get("clean_text") or rep.get("raw_text") or "")
        normalized_text = re.sub(r"\bTroponin\s*(?:\||l)\b", "Troponin I", clean_text)
        normalized_text = re.sub(r"\bRlood Pressure\b", "Blood Pressure", normalized_text, flags=re.IGNORECASE)
        analysis = rep.get("analysis_result") if isinstance(rep.get("analysis_result"), dict) else {}
        analysis_labs = analysis.get("labs") if isinstance(analysis.get("labs"), dict) else {}

        # Extract Blood Pressure pair (Systolic / Diastolic)
        bp_match = re.search(
            r"\bBlood\s+Pressure\s*[:\-\*•]?\s*(\d{2,3})\s*/\s*(\d{2,3})\s*(?:mmHg|mm\s*Hg)?",
            normalized_text,
            re.IGNORECASE,
        )
        if bp_match:
            _record_point("Systolic Blood Pressure", "mmHg", 90.0, 120.0, date_str, float(bp_match.group(1)))
            _record_point("Diastolic Blood Pressure", "mmHg", 60.0, 80.0, date_str, float(bp_match.group(2)))

        for disp_name, unit, n_min, n_max, labs_key, pattern in _LAB_METRIC_SPECS:
            val: Optional[float] = None
            if labs_key and analysis_labs.get(labs_key) is not None:
                try:
                    val = float(analysis_labs[labs_key])
                except (TypeError, ValueError):
                    val = None

            if val is None and normalized_text:
                m = re.search(pattern, normalized_text, re.IGNORECASE)
                if m:
                    try:
                        candidate = float(m.group(1))
                        # Guard against impossible physiological noise or accidental 0 on vital signs
                        if disp_name in ("Heart Rate", "Oxygen Saturation (SpO2)", "Body Temperature") and candidate <= 0:
                            candidate = None
                        val = candidate
                    except (TypeError, ValueError):
                        val = None

            if val is not None:
                _record_point(disp_name, unit, n_min, n_max, date_str, val)

    results: List[LabResultItem] = []
    for entry in series_map.values():
        pts: List[LabDataPointItem] = entry["points"]
        if not pts:
            continue
        latest_val = pts[-1].value
        status = _classify_lab_status(latest_val, entry["normal_min"], entry["normal_max"], entry["name"])
        results.append(
            LabResultItem(
                name=entry["name"],
                unit=entry["unit"],
                latest_value=latest_val,
                normal_min=entry["normal_min"],
                normal_max=entry["normal_max"],
                trend=pts,
                status=status,
            )
        )
    return results


def _map_ddi_severity(mechanism_category: Optional[str], description: str) -> str:
    cat = (mechanism_category or "").lower()
    desc = (description or "").lower()
    if any(k in cat for k in ("toxicity", "qt_prolongation", "serotonin", "contraindicated")) or any(
        k in desc for k in ("bleeding", "hemorrhage", "fatal", "arrhythmia", "severe")
    ):
        return "high"
    if any(k in cat for k in ("increased_pharmacodynamic", "increased_serum", "decreased_efficacy", "antagonism")):
        return "moderate"
    return "low"


def _compute_real_medication_safety(
    medications: List[MedicationItem], conditions: List[MedicalConditionItem]
) -> Tuple[MedicationSafetyResponse, Dict[str, List[str]]]:
    """
    Runs deterministic MedicationSafetyEngine screening on this user's real active meds & conditions.
    Also collects real PubMed / reference citations for Knowledge Graph provenance.
    """
    active_names = [
        m.name for m in medications if m.status in ("active", "paused")
    ]
    cond_names = [c.name for c in conditions]

    if not active_names:
        return MedicationSafetyResponse(drug_drug=[], drug_disease=[], drug_food=[]), {}

    engine = get_safety_engine()
    safety_res = engine.check_comprehensive_safety(medicines=active_names, conditions=cond_names)

    evidence_map: Dict[str, List[str]] = {}
    ddi_items: List[DrugInteractionItem] = []
    for d in safety_res.ddi_results:
        if not d.interaction_detected:
            continue
        desc = d.description or d.safety_guidance or "Documented pharmacokinetic or pharmacodynamic interaction."
        sev = _map_ddi_severity(d.mechanism_category, desc)
        ddi_items.append(
            DrugInteractionItem(
                drug_a=d.drug_a.raw_name,
                drug_b=d.drug_b.raw_name,
                severity=sev,
                description=desc,
            )
        )
        key = f"ddi:{d.drug_a.raw_name.lower()}:{d.drug_b.raw_name.lower()}"
        evidence_map[key] = [d.evidence_source] if d.evidence_source else ["DrugBank 6.0 Knowledgebase"]

    disease_items: List[DiseaseInteractionItem] = []
    seen_dd_pairs = set()
    for dc in safety_res.drug_disease_results:
        if not dc.association_found:
            continue
        pair_key = (dc.drug.raw_name.lower(), dc.disease.raw_name.lower())
        if pair_key in seen_dd_pairs:
            continue
        seen_dd_pairs.add(pair_key)
        is_therapeutic = bool(dc.is_therapeutic_indication)
        sev = "low" if is_therapeutic else "moderate"
        prefix = "Therapeutic indication (CTD): " if is_therapeutic else "Clinical caution (CTD): "
        desc = prefix + (dc.clinical_interpretation or dc.safety_guidance or "").replace("**", "").strip()
        disease_items.append(
            DiseaseInteractionItem(
                drug=dc.drug.raw_name,
                condition=dc.disease.raw_name,
                severity=sev,
                description=desc,
            )
        )
        pmids: List[str] = []
        for ev in dc.evidence_items or []:
            raw_pmids = getattr(ev, "pubmed_ids", None) or (ev.get("pubmed_ids") if isinstance(ev, dict) else "")
            if raw_pmids:
                for p in str(raw_pmids).split("|"):
                    p = p.strip()
                    if p.isdigit() and p not in pmids:
                        pmids.append(p)
                    if len(pmids) >= 2:
                        break
            if len(pmids) >= 2:
                break
        key = f"dc:{dc.drug.raw_name.lower()}:{dc.disease.raw_name.lower()}"
        if pmids:
            evidence_map[key] = [f"PMID:{p}" for p in pmids]
        elif dc.evidence_source:
            evidence_map[key] = [dc.evidence_source]

    food_items: List[FoodInteractionItem] = []
    seen_df = set()
    for df in safety_res.dfi_results:
        if not df.interaction_detected:
            continue
        instructions = df.relevant_instructions or df.instructions or []
        for inst in instructions:
            inst_text = getattr(inst, "instruction", None) or (inst.get("instruction") if isinstance(inst, dict) else "")
            cats = getattr(inst, "categories", None) or (inst.get("categories") if isinstance(inst, dict) else []) or []
            if not inst_text:
                continue
            low_t = inst_text.lower()
            if "take with or without food" in low_t or "full glass of water" in low_t:
                continue
            if "grapefruit" in cats or "grapefruit" in low_t:
                food_label = "Grapefruit / Grapefruit Juice"
                sev = "moderate"
            elif "alcohol" in cats or "alcohol" in low_t:
                food_label = "Alcohol"
                sev = "moderate"
            elif "st. john's wort" in low_t:
                food_label = "St. John's Wort / Herbal Supplements"
                sev = "moderate"
            elif "anticoagulant" in low_t or "antiplatelet" in low_t:
                food_label = "Antiplatelet Herbs (Garlic, Ginger, Ginkgo)"
                sev = "moderate"
            elif "licorice" in low_t:
                food_label = "Natural Licorice"
                sev = "low"
            else:
                food_label = "Meal Timing / Dietary Guidance"
                sev = "low"

            df_key = (df.drug.raw_name.lower(), food_label.lower())
            if df_key in seen_df:
                continue
            seen_df.add(df_key)
            food_items.append(
                FoodInteractionItem(
                    drug=df.drug.raw_name,
                    food=food_label,
                    severity=sev,
                    description=inst_text,
                )
            )

    return (
        MedicationSafetyResponse(
            drug_drug=ddi_items,
            drug_disease=disease_items,
            drug_food=food_items,
        ),
        evidence_map,
    )


def _generate_clinical_recommendations(
    conditions: List[MedicalConditionItem],
    medications: List[MedicationItem],
    safety: MedicationSafetyResponse,
    lab_results: List[LabResultItem],
    processed_reports: List[Dict[str, Any]],
    prescriber: Optional[str],
) -> Optional[ClinicalRecommendationsResponse]:
    """Synthesizes personalized guidance anchored directly in the user's real reports, labs, and meds."""
    if not processed_reports and not conditions and not medications and not lab_results:
        return None

    abnormal_labs = [l for l in lab_results if l.status != "normal"]
    critical_labs = [l for l in lab_results if l.status == "critical"]
    med_names_low = {m.name.lower() for m in medications}
    cond_names_low = " ".join(c.name.lower() for c in conditions)
    has_cardiac = any(
        k in cond_names_low
        for k in ("myocardial infarction", "stemi", "nstemi", "coronary", "heart failure", "angina")
    ) or any(l.name in ("Troponin I", "CK-MB", "BNP", "Left Ventricular Ejection Fraction (LVEF)") for l in lab_results)

    if critical_labs or any(c.severity == "critical" for c in conditions):
        overall_risk = "critical" if critical_labs else "high"
    elif (
        len(abnormal_labs) >= 2
        or any(c.severity == "high" for c in conditions)
        or any(d.severity == "high" for d in safety.drug_drug)
    ):
        overall_risk = "high"
    elif abnormal_labs or conditions or safety.drug_drug:
        overall_risk = "moderate"
    else:
        overall_risk = "low"

    # Build factual risk explanation
    summary_parts: List[str] = []
    if conditions:
        summary_parts.append(
            f"Active clinical conditions on record: {', '.join(c.name for c in conditions[:4])}."
        )
    if abnormal_labs:
        top_ab = ", ".join(f"{l.name} ({l.latest_value} {l.unit})" for l in abnormal_labs[:4])
        summary_parts.append(f"Flagged diagnostic measurements: {top_ab}.")
    if safety.drug_drug:
        summary_parts.append(
            f"{len(safety.drug_drug)} documented drug–drug interaction(s) detected across {len(medications)} active medication(s)."
        )
    if not summary_parts:
        summary_parts.append(
            f"Reviewed {len(processed_reports)} processed report(s) with no critical lab abnormalities flagged."
        )
    risk_explanation = " ".join(summary_parts)

    precautions: List[str] = []
    self_care: List[str] = []
    diet: List[str] = []
    lifestyle: List[str] = []
    medication_alerts: List[str] = []
    consult_doctor: List[str] = []

    if has_cardiac:
        precautions.append("Seek emergency medical care immediately for recurrent chest pain, pressure, shortness of breath, dizziness, or jaw/arm pain.")
        precautions.append("Monitor resting blood pressure and heart rate regularly and log sudden drops in blood pressure or bradycardia.")
        self_care.append("Adhere strictly to prescribed cardiac rehabilitation milestones and avoid strenuous exertion until cleared by your cardiologist.")
        diet.append("Follow a heart-healthy, low-sodium (< 1,500–2,000 mg/day), low-saturated-fat Mediterranean or DASH eating pattern.")
        lifestyle.append("Attend structured cardiac rehabilitation and avoid tobacco/nicotine exposure completely.")

    if "aspirin" in med_names_low or "ticagrelor" in med_names_low or "clopidogrel" in med_names_low:
        precautions.append("Watch for unusual bruising, black/tarry stools, gum bleeding, or prolonged bleeding while on antiplatelet therapy.")
        medication_alerts.append(
            "Do NOT stop antiplatelet therapy (such as Aspirin or Ticagrelor) abruptly without direct cardiologist approval."
        )

    if "atorvastatin" in med_names_low or "rosuvastatin" in med_names_low:
        medication_alerts.append("Report any unexplained muscle pain, tenderness, weakness, or dark urine while taking statin therapy.")
        diet.append("Avoid grapefruit and grapefruit juice completely to prevent elevated statin and antiplatelet blood levels.")

    if "metoprolol" in med_names_low:
        medication_alerts.append("Take Metoprolol consistently with food and avoid sudden discontinuation to prevent rebound tachycardia or hypertension.")

    for fi in safety.drug_food[:3]:
        msg = f"{fi.drug} & {fi.food}: {fi.description}"
        if msg not in diet:
            diet.append(msg)

    if any("glucose" in l.name.lower() or "hba1c" in l.name.lower() for l in abnormal_labs) or "diabetes" in cond_names_low:
        precautions.append("Monitor fasting and post-prandial blood glucose trends regularly.")
        diet.append("Limit refined sugars and simple carbohydrates; emphasize high-fiber whole grains and legumes.")

    if any("blood pressure" in l.name.lower() and l.status != "normal" for l in lab_results) or "hypertension" in cond_names_low:
        self_care.append("Record home blood pressure twice weekly at rest (target individualized with your doctor).")

    # Fallback general items only if lists stayed sparse
    if not self_care:
        self_care.append("Keep an updated log of all symptoms, vital signs, and medication adherence for upcoming visits.")
    if not lifestyle:
        lifestyle.append("Engage in physician-cleared, gradual physical activity and maintain 7–8 hours of restorative sleep.")
    if not precautions:
        precautions.append("Review any new OTC pain relievers or herbal supplements with your pharmacist before combining with your prescriptions.")

    doctor_label = prescriber or "your treating specialist"
    if has_cardiac:
        consult_doctor.append(f"Schedule ongoing cardiology follow-up with {doctor_label} to review LVEF recovery and lipid/biomarker targets.")
    else:
        consult_doctor.append(f"Share your latest report trends and active medication list during your next appointment with {doctor_label}.")
    if safety.drug_drug:
        consult_doctor.append(
            f"Verify monitoring plan for active drug combinations ({safety.drug_drug[0].drug_a} + {safety.drug_drug[0].drug_b})."
        )

    return ClinicalRecommendationsResponse(
        overall_risk=overall_risk,
        risk_explanation=risk_explanation,
        precautions=precautions,
        self_care=self_care,
        diet=diet,
        lifestyle=lifestyle,
        medication_alerts=medication_alerts,
        consult_doctor=consult_doctor,
    )


async def _collect_real_reminders(
    uid: str,
    medications: List[MedicationItem],
    conditions: List[MedicalConditionItem],
    lab_results: List[LabResultItem],
    processed_reports: List[Dict[str, Any]],
    prescriber: Optional[str],
) -> List[ReminderItem]:
    """Loads persisted reminders/appointments, or builds grounded reminders from active prescriptions & follow-ups."""
    reminders: List[ReminderItem] = []

    try:
        rem_docs = await medicine_reminders_collection().find({"uid": uid}).sort("due_at", 1).to_list(length=10)
        for doc in rem_docs:
            reminders.append(
                ReminderItem(
                    id=str(doc.get("_id")),
                    type=str(doc.get("type") or "medicine"),
                    title=str(doc.get("title") or "Medication Reminder"),
                    description=str(doc.get("description") or ""),
                    due_at=_format_iso_date(doc.get("due_at")),
                    completed=bool(doc.get("completed", False)),
                )
            )
        appt_docs = await appointments_collection().find({"patient_id": uid}).sort("scheduled_at", 1).to_list(length=5)
        for doc in appt_docs:
            reminders.append(
                ReminderItem(
                    id=f"appt_{doc.get('_id')}",
                    type="appointment",
                    title=str(doc.get("title") or "Clinical Follow-Up"),
                    description=str(doc.get("reason") or "Scheduled medical follow-up"),
                    due_at=_format_iso_date(doc.get("scheduled_at")),
                    completed=bool(doc.get("status") == "completed"),
                )
            )
    except Exception as exc:
        logger.warning(f"Persisted reminder query failed for {uid}: {exc}")

    if reminders:
        return reminders

    if not processed_reports and not medications and not conditions:
        return []

    base_dt = datetime.now(timezone.utc)
    if processed_reports and isinstance(processed_reports[-1].get("created_at"), datetime):
        base_dt = processed_reports[-1]["created_at"]

    for idx, med in enumerate([m for m in medications if m.status == "active"][:4]):
        dose_txt = f" ({med.dosage})" if med.dosage and med.dosage != "Per clinical report" else ""
        reminders.append(
            ReminderItem(
                id=f"rem_med_{idx + 1}",
                type="medicine",
                title=f"{med.name}{dose_txt} — Prescribed Regimen",
                description=f"{med.frequency}. Prescribed per clinical report ({med.prescribed_by or 'Attending Physician'}).",
                due_at=(base_dt + timedelta(days=1)).strftime("%Y-%m-%d"),
                completed=False,
            )
        )

    flagged_labs = [l for l in lab_results if l.status in ("high", "low", "critical")]
    if flagged_labs:
        top_names = ", ".join(l.name for l in flagged_labs[:3])
        reminders.append(
            ReminderItem(
                id="rem_lab_follow",
                type="health_alert",
                title=f"Monitor Flagged Metrics ({top_names})",
                description=f"Track repeat values with your physician following abnormal reading in your latest report.",
                due_at=(base_dt + timedelta(days=7)).strftime("%Y-%m-%d"),
                completed=False,
            )
        )

    if conditions:
        doc_label = prescriber or "your treating physician"
        reminders.append(
            ReminderItem(
                id="rem_cond_followup",
                type="appointment",
                title=f"Follow-Up: {conditions[0].name}",
                description=f"Clinical follow-up consultation with {doc_label} and adherence review.",
                due_at=(base_dt + timedelta(days=14)).strftime("%Y-%m-%d"),
                completed=False,
            )
        )

    return reminders


async def get_full_dashboard_data(uid: str) -> FullDashboardResponse:
    """
    Synthesizes real per-user clinical data strictly from uploaded medical reports,
    standardized entities, medication reconciliation history, safety engine results,
    and user profile — with zero hardcoded clinical records.
    """
    user = await _get_user(uid)
    profile = await _get_profile(uid, user)
    processed_reports = await _fetch_user_reports(uid, processed_only=True)
    profile = _enrich_profile_from_reports(profile, processed_reports)

    conditions = await _collect_real_conditions(uid, processed_reports, profile)
    medications, latest_prescriber = await _collect_real_medications(uid, processed_reports)
    safety, _ = _compute_real_medication_safety(medications, conditions)
    lab_results = _collect_real_lab_results(processed_reports)
    clinical_recommendations = _generate_clinical_recommendations(
        conditions, medications, safety, lab_results, processed_reports, latest_prescriber
    )
    reminders = await _collect_real_reminders(
        uid, medications, conditions, lab_results, processed_reports, latest_prescriber
    )

    return FullDashboardResponse(
        conditions=conditions,
        medications=medications,
        medication_safety=safety,
        clinical_recommendations=clinical_recommendations,
        lab_results=lab_results,
        reminders=reminders,
    )


async def get_patient_knowledge_graph(uid: str) -> KnowledgeGraphResponse:
    """
    Constructs a 2-hop Clinical Knowledge Graph strictly from the authenticated user's
    verified profile, real report conditions/medications, live safety interactions,
    Neo4j provenance (when present), and real corpus/PubMed citations.
    """
    user = await _get_user(uid)
    profile = await _get_profile(uid, user)
    processed_reports = await _fetch_user_reports(uid, processed_only=True)
    profile = _enrich_profile_from_reports(profile, processed_reports)

    dash = await get_full_dashboard_data(uid)
    _, evidence_map = _compute_real_medication_safety(dash.medications, dash.conditions)

    # Attempt optional Neo4j graph enrichment without failing if Neo4j is offline
    neo4j_ctx: Dict[str, Any] = {}
    neo4j_prov: Dict[str, Any] = {}
    try:
        neo4j_ctx = await get_patient_graph_context(uid, owner_user_id=uid) or {}
        neo4j_prov = await get_patient_interaction_graph_provenance(uid, owner_user_id=uid) or {}
    except Exception as exc:
        logger.debug(f"Neo4j graph lookup skipped/fallback for {uid}: {exc}")

    patient_name = (
        (profile.full_name if profile and profile.full_name and profile.full_name != "Patient" else None)
        or user.display_name
        or "Patient"
    )

    nodes: List[GraphNodeItem] = []
    edges: List[GraphEdgeItem] = []
    added_node_ids = set()

    def add_node(node: GraphNodeItem) -> None:
        if node.id not in added_node_ids:
            added_node_ids.add(node.id)
            nodes.append(node)

    # 1. Central Patient Node (real demographics only; null if undocumented)
    add_node(
        GraphNodeItem(
            id=f"patient_{uid}",
            label="Patient",
            name=patient_name,
            category="patient",
            status="active",
            details={
                "age": profile.age if profile else None,
                "gender": profile.gender if profile else None,
                "blood_group": profile.blood_group if profile else None,
                "uid": uid,
            },
        )
    )

    # 2. Condition Nodes
    cond_id_by_name: Dict[str, str] = {}
    for idx, cond in enumerate(dash.conditions):
        cid = f"cond_{idx + 1}"
        cond_id_by_name[cond.name.lower()] = cid
        add_node(
            GraphNodeItem(
                id=cid,
                label="Disease",
                name=cond.name,
                category="condition",
                status="ACTIVE",
                severity=cond.severity,
                details={
                    "icd_code": cond.icd_code,
                    "diagnosed_at": cond.diagnosed_at,
                    "assertion": "PRESENT",
                    "source": "Report NER & Clinical Standardization",
                },
            )
        )
        edges.append(
            GraphEdgeItem(
                id=f"edge_pat_{cid}",
                source=f"patient_{uid}",
                target=cid,
                label="HAS_CONDITION",
            )
        )

    # 3. Medication Nodes
    med_id_by_name: Dict[str, str] = {}
    for idx, med in enumerate(dash.medications):
        mid = f"med_{idx + 1}"
        med_id_by_name[med.name.lower()] = mid
        med_id_by_name[(normalize_drug_name(med.name) or med.name).lower()] = mid
        add_node(
            GraphNodeItem(
                id=mid,
                label="Medication",
                name=med.name,
                category="medication",
                status="CURRENTLY_PRESCRIBED" if med.status == "active" else med.status.upper(),
                details={
                    "dosage": med.dosage,
                    "frequency": med.frequency,
                    "prescribed_by": med.prescribed_by,
                    "start_date": med.start_date,
                },
            )
        )
        edges.append(
            GraphEdgeItem(
                id=f"edge_pat_{mid}",
                source=f"patient_{uid}",
                target=mid,
                label="PRESCRIBED",
            )
        )

    def _attach_evidence(int_id: str, ev_labels: List[str]) -> None:
        for lbl in ev_labels[:2]:
            is_pmid = lbl.startswith("PMID:")
            pmid_val = lbl.split(":", 1)[1] if is_pmid else None
            ev_name = f"PubMed PMID:{pmid_val}" if is_pmid else lbl
            ev_slug = re.sub(r"[^a-z0-9]+", "_", ev_name.lower()).strip("_")[:48]
            ev_id = f"ev_{ev_slug}"
            add_node(
                GraphNodeItem(
                    id=ev_id,
                    label="EvidenceSource",
                    name=ev_name,
                    category="evidence",
                    status="VERIFIED",
                    details={
                        "pmid": pmid_val,
                        "source": "NCBI PubMed / CTD" if is_pmid else lbl,
                        "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid_val}/" if is_pmid else None,
                    },
                )
            )
            edges.append(
                GraphEdgeItem(
                    id=f"edge_{int_id}_{ev_id}",
                    source=int_id,
                    target=ev_id,
                    label="EVIDENCED_BY",
                )
            )

    # 4. Drug–Drug Interactions
    for idx, ddi in enumerate(dash.medication_safety.drug_drug):
        int_id = f"ddi_{idx + 1}"
        add_node(
            GraphNodeItem(
                id=int_id,
                label="Interaction",
                name=f"{ddi.drug_a} ↔ {ddi.drug_b}",
                category="interaction",
                status="DDI",
                severity=ddi.severity,
                details={
                    "type": "Drug-Drug Interaction",
                    "description": ddi.description,
                },
            )
        )
        m1 = med_id_by_name.get(ddi.drug_a.lower()) or med_id_by_name.get((normalize_drug_name(ddi.drug_a) or "").lower())
        m2 = med_id_by_name.get(ddi.drug_b.lower()) or med_id_by_name.get((normalize_drug_name(ddi.drug_b) or "").lower())
        if m1:
            edges.append(GraphEdgeItem(id=f"e_{m1}_{int_id}", source=m1, target=int_id, label="INTERACTS_IN", severity=ddi.severity))
        if m2:
            edges.append(GraphEdgeItem(id=f"e_{m2}_{int_id}", source=m2, target=int_id, label="INTERACTS_IN", severity=ddi.severity))

        ev_key = f"ddi:{ddi.drug_a.lower()}:{ddi.drug_b.lower()}"
        _attach_evidence(int_id, evidence_map.get(ev_key, ["DrugBank 6.0 Knowledgebase"]))

    # 5. Drug–Disease Associations
    for idx, dc in enumerate(dash.medication_safety.drug_disease):
        int_id = f"dc_{idx + 1}"
        add_node(
            GraphNodeItem(
                id=int_id,
                label="Interaction",
                name=f"{dc.drug} ↔ {dc.condition}",
                category="interaction",
                status="DRUG_DISEASE",
                severity=dc.severity,
                details={
                    "type": "Drug-Disease Evidence",
                    "description": dc.description,
                },
            )
        )
        mid = med_id_by_name.get(dc.drug.lower()) or med_id_by_name.get((normalize_drug_name(dc.drug) or "").lower())
        cid = cond_id_by_name.get(dc.condition.lower())
        if mid:
            edges.append(GraphEdgeItem(id=f"e_{mid}_{int_id}", source=mid, target=int_id, label="INDICATES_OR_MODIFIES", severity=dc.severity))
        if cid:
            edges.append(GraphEdgeItem(id=f"e_{cid}_{int_id}", source=int_id, target=cid, label="ASSOCIATED_WITH", severity=dc.severity))

        ev_key = f"dc:{dc.drug.lower()}:{dc.condition.lower()}"
        _attach_evidence(int_id, evidence_map.get(ev_key, ["Comparative Toxicogenomics Database (CTD)"]))

    source_mode = "neo4j_live" if (neo4j_prov.get("has_graph_provenance") or neo4j_ctx.get("diseases")) else "mongodb_clinical_graph"
    return KnowledgeGraphResponse(
        patient_id=uid,
        nodes=nodes,
        edges=edges,
        total_nodes=len(nodes),
        total_edges=len(edges),
        source=source_mode,
    )

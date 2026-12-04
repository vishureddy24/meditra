"""
Typed accessors for every MongoDB collection used in Phase 1.

Collections
-----------
users               — Firebase UID → basic account record
patient_profiles    — extended health profile per user
reports             — uploaded medical report metadata
chat_history        — reserved for Phase 2 AI chat
recommendations     — reserved for Phase 2 AI insights
medicine_reminders  — reserved for Phase 2 reminders
"""

from motor.motor_asyncio import AsyncIOMotorCollection
from .connection import get_database


def users_collection() -> AsyncIOMotorCollection:
    return get_database()["users"]


def patient_profiles_collection() -> AsyncIOMotorCollection:
    return get_database()["patient_profiles"]


def reports_collection() -> AsyncIOMotorCollection:
    return get_database()["reports"]


def chat_history_collection() -> AsyncIOMotorCollection:
    return get_database()["chat_history"]


def notifications_collection() -> AsyncIOMotorCollection:
    return get_database()["notifications"]


def features_collection() -> AsyncIOMotorCollection:
    return get_database()["features"]


def recommendations_collection() -> AsyncIOMotorCollection:
    return get_database()["recommendations"]


def medicine_reminders_collection() -> AsyncIOMotorCollection:
    return get_database()["medicine_reminders"]


def admin_otps_collection() -> AsyncIOMotorCollection:
    return get_database()["admin_otps"]


def patient_doctor_access_collection() -> AsyncIOMotorCollection:
    return get_database()["patient_doctor_access"]


def audit_logs_collection() -> AsyncIOMotorCollection:
    return get_database()["audit_logs"]


def sessions_collection() -> AsyncIOMotorCollection:
    return get_database()["sessions"]


def mfa_credentials_collection() -> AsyncIOMotorCollection:
    return get_database()["mfa_credentials"]


def doctor_applications_collection() -> AsyncIOMotorCollection:
    return get_database()["doctor_applications"]


def hospitals_collection() -> AsyncIOMotorCollection:
    return get_database()["hospitals"]


def hospital_members_collection() -> AsyncIOMotorCollection:
    return get_database()["hospital_members"]


def appointments_collection() -> AsyncIOMotorCollection:
    return get_database()["appointments"]


def consent_records_collection() -> AsyncIOMotorCollection:
    return get_database()["consent_records"]


def report_access_grants_collection() -> AsyncIOMotorCollection:
    return get_database()["report_access_grants"]


def analysis_jobs_collection() -> AsyncIOMotorCollection:
    return get_database()["analysis_jobs"]


def n8n_service_credentials_collection() -> AsyncIOMotorCollection:
    return get_database()["n8n_service_credentials"]


def rate_limits_collection() -> AsyncIOMotorCollection:
    return get_database()["rate_limits"]


def medical_entities_collection() -> AsyncIOMotorCollection:
    return get_database()["medical_entities"]


def chat_conversations_collection() -> AsyncIOMotorCollection:
    return get_database()["chat_conversations"]


def standardized_medical_entities_collection() -> AsyncIOMotorCollection:
    return get_database()["standardized_medical_entities"]


def medication_reconciliation_history_collection() -> AsyncIOMotorCollection:
    return get_database()["medication_reconciliation_history"]


def patient_interaction_analyses_collection() -> AsyncIOMotorCollection:
    return get_database()["patient_interaction_analyses"]


def interaction_evidence_collection() -> AsyncIOMotorCollection:
    return get_database()["interaction_evidence"]


def interaction_audit_logs_collection() -> AsyncIOMotorCollection:
    return get_database()["interaction_audit_logs"]


def pharmacy_orders_collection() -> AsyncIOMotorCollection:
    return get_database()["pharmacy_orders"]


def pharmacy_catalog_collection() -> AsyncIOMotorCollection:
    return get_database()["pharmacy_catalog"]


def pharmacy_audit_logs_collection() -> AsyncIOMotorCollection:
    return get_database()["pharmacy_audit_logs"]


def hospital_patient_access_collection() -> AsyncIOMotorCollection:
    return get_database()["hospital_patient_access"]


def clinical_access_audit_collection() -> AsyncIOMotorCollection:
    return get_database()["clinical_access_audit"]





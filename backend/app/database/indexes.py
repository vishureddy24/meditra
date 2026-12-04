"""
Creates all required MongoDB indexes on startup.
Calling this is idempotent — existing indexes are left unchanged, and conflicting legacy indexes are safely updated.
"""

from pymongo import ASCENDING, DESCENDING, TEXT
from pymongo.errors import OperationFailure, PyMongoError
from .collections import (
    users_collection,
    patient_profiles_collection,
    reports_collection,
    admin_otps_collection,
    patient_doctor_access_collection,
    audit_logs_collection,
    sessions_collection,
    mfa_credentials_collection,
    doctor_applications_collection,
    hospitals_collection,
    hospital_members_collection,
    appointments_collection,
    consent_records_collection,
    report_access_grants_collection,
    rate_limits_collection,
    standardized_medical_entities_collection,
    pharmacy_catalog_collection,
    pharmacy_orders_collection,
    pharmacy_audit_logs_collection,
    hospital_patient_access_collection,
    clinical_access_audit_collection,
)


async def safe_create_index(coll_func, keys, **kwargs):
    """
    Safely creates an index. If an index with the same name exists with a different spec,
    drops the old conflicting index and recreates the updated spec.
    Catches transient PyMongo errors to prevent server startup failure.
    """
    try:
        await coll_func().create_index(keys, **kwargs)
    except OperationFailure as e:
        if e.code in (85, 86):  # IndexOptionsConflict / IndexKeySpecsConflict
            name = kwargs.get("name")
            if not name:
                name = "_".join(f"{k}_{v}" for k, v in keys)
            try:
                await coll_func().drop_index(name)
                await coll_func().create_index(keys, **kwargs)
            except Exception as drop_err:
                print(f"[DB Index Warning] Failed to update index {name}: {drop_err}")
        else:
            print(f"[DB Index Warning] Index creation failed: {e}")
    except PyMongoError as pme:
        print(f"[DB Index Warning] Transient DB error creating index: {pme}")


async def create_indexes() -> None:
    # -------------------------------------------------------------
    # Users
    # -------------------------------------------------------------
    await safe_create_index(users_collection, [("uid", ASCENDING)], unique=True, background=True)
    await safe_create_index(
        users_collection,
        [("email_normalized", ASCENDING)],
        unique=True,
        partialFilterExpression={"email_normalized": {"$type": "string"}},
        background=True
    )
    await safe_create_index(
        users_collection,
        [("phone_normalized", ASCENDING)],
        unique=True,
        partialFilterExpression={"phone_normalized": {"$type": "string"}},
        background=True
    )
    await safe_create_index(
        users_collection,
        [("auth_provider_id", ASCENDING)],
        unique=True,
        partialFilterExpression={"auth_provider_id": {"$type": "string"}},
        background=True
    )
    await safe_create_index(
        users_collection,
        [("username_normalized", ASCENDING)],
        unique=True,
        partialFilterExpression={"username_normalized": {"$type": "string"}},
        background=True
    )
    await safe_create_index(
        users_collection,
        [("public_profile_id", ASCENDING)],
        unique=True,
        partialFilterExpression={"public_profile_id": {"$type": "string"}},
        background=True
    )
    await safe_create_index(
        users_collection,
        [("patient_slug", ASCENDING)],
        unique=True,
        partialFilterExpression={"patient_slug": {"$type": "string"}},
        background=True
    )
    await safe_create_index(users_collection, [("role", ASCENDING)], background=True)

    # -------------------------------------------------------------
    # Patient Profiles
    # -------------------------------------------------------------
    await safe_create_index(patient_profiles_collection, [("uid", ASCENDING)], unique=True, background=True)
    await safe_create_index(
        patient_profiles_collection,
        [("patient_slug", ASCENDING)],
        unique=True,
        partialFilterExpression={"patient_slug": {"$type": "string"}},
        background=True
    )

    # -------------------------------------------------------------
    # Reports
    # -------------------------------------------------------------
    await safe_create_index(reports_collection, [("uid", ASCENDING), ("created_at", DESCENDING)], background=True)
    await safe_create_index(reports_collection, [("file_id", ASCENDING)], unique=True, background=True)

    # -------------------------------------------------------------
    # Admin OTP (TTL index on expires_at)
    # -------------------------------------------------------------
    await safe_create_index(admin_otps_collection, [("expires_at", ASCENDING)], expireAfterSeconds=0, background=True)
    await safe_create_index(admin_otps_collection, [("email", ASCENDING)], background=True)

    # -------------------------------------------------------------
    # Sessions (TTL index on expires_at)
    # -------------------------------------------------------------
    await safe_create_index(sessions_collection, [("token_hash", ASCENDING)], unique=True, background=True)
    await safe_create_index(sessions_collection, [("expires_at", ASCENDING)], expireAfterSeconds=0, background=True)

    # -------------------------------------------------------------
    # MFA Credentials
    # -------------------------------------------------------------
    await safe_create_index(mfa_credentials_collection, [("user_id", ASCENDING)], background=True)

    # -------------------------------------------------------------
    # Doctor Applications
    # -------------------------------------------------------------
    await safe_create_index(doctor_applications_collection, [("user_id", ASCENDING)], unique=True, background=True)
    await safe_create_index(
        doctor_applications_collection,
        [
            ("registration_number_normalized", ASCENDING),
            ("medical_council_normalized", ASCENDING),
            ("country_normalized", ASCENDING),
        ],
        unique=True,
        partialFilterExpression={
            "registration_number_normalized": {"$type": "string"},
            "medical_council_normalized": {"$type": "string"},
            "country_normalized": {"$type": "string"},
        },
        background=True
    )

    # -------------------------------------------------------------
    # Hospitals
    # -------------------------------------------------------------
    await safe_create_index(hospitals_collection, [("name_normalized", ASCENDING)], unique=True, background=True)

    # -------------------------------------------------------------
    # Hospital Members
    # -------------------------------------------------------------
    await safe_create_index(hospital_members_collection, [("hospital_id", ASCENDING), ("user_id", ASCENDING)], unique=True, background=True)

    # -------------------------------------------------------------
    # Appointments
    # -------------------------------------------------------------
    await safe_create_index(appointments_collection, [("patient_id", ASCENDING)], background=True)
    await safe_create_index(appointments_collection, [("doctor_id", ASCENDING)], background=True)
    await safe_create_index(appointments_collection, [("hospital_id", ASCENDING)], background=True)

    # -------------------------------------------------------------
    # Consent Records
    # -------------------------------------------------------------
    await safe_create_index(consent_records_collection, [("patient_id", ASCENDING), ("doctor_id", ASCENDING), ("status", ASCENDING)], background=True)

    # -------------------------------------------------------------
    # Report Access Grants (Compound indices for rapid RBAC checks)
    # -------------------------------------------------------------
    await safe_create_index(
        report_access_grants_collection,
        [
            ("doctor_id", ASCENDING),
            ("patient_id", ASCENDING),
            ("status", ASCENDING),
            ("expires_at", ASCENDING),
        ],
        background=True
    )
    await safe_create_index(report_access_grants_collection, [("appointment_id", ASCENDING), ("status", ASCENDING)], background=True)
    await safe_create_index(report_access_grants_collection, [("patient_id", ASCENDING), ("status", ASCENDING)], background=True)

    # -------------------------------------------------------------
    # Audit Logs (Historical events chain)
    # -------------------------------------------------------------
    await safe_create_index(audit_logs_collection, [("actor_user_id", ASCENDING)], background=True)
    await safe_create_index(audit_logs_collection, [("patient_id", ASCENDING)], background=True)
    await safe_create_index(audit_logs_collection, [("timestamp", DESCENDING)], background=True)
    await safe_create_index(audit_logs_collection, [("sequence_number", ASCENDING)], unique=True, background=True)

    # -------------------------------------------------------------
    # Rate Limits (TTL index on expires_at)
    # -------------------------------------------------------------
    await safe_create_index(rate_limits_collection, [("key", ASCENDING)], unique=True, background=True)
    await safe_create_index(rate_limits_collection, [("expires_at", ASCENDING)], expireAfterSeconds=0, background=True)

    # -------------------------------------------------------------
    # Standardized Medical Entities (Workflow 3)
    # -------------------------------------------------------------
    await safe_create_index(
        standardized_medical_entities_collection,
        [("report_id", ASCENDING), ("source_text", ASCENDING), ("entity_type", ASCENDING)],
        background=True
    )
    await safe_create_index(
        standardized_medical_entities_collection,
        [("patient_id", ASCENDING)],
        background=True
    )

    # -------------------------------------------------------------
    # Clinical Interaction Intelligence & Medication Reconciliation
    # -------------------------------------------------------------
    from .collections import (
        medication_reconciliation_history_collection,
        patient_interaction_analyses_collection,
        interaction_evidence_collection,
        interaction_audit_logs_collection,
    )

    await safe_create_index(
        medication_reconciliation_history_collection,
        [("reconciliation_id", ASCENDING)],
        unique=True,
        background=True
    )

    await safe_create_index(
        medication_reconciliation_history_collection,
        [("owner_user_id", ASCENDING), ("patient_id", ASCENDING), ("reconciled_at", DESCENDING)],
        background=True
    )

    await safe_create_index(
        patient_interaction_analyses_collection,
        [("analysis_id", ASCENDING)],
        unique=True,
        background=True
    )

    await safe_create_index(
        patient_interaction_analyses_collection,
        [("owner_user_id", ASCENDING), ("patient_id", ASCENDING), ("analysis_timestamp", DESCENDING)],
        background=True
    )

    await safe_create_index(
        interaction_evidence_collection,
        [("evidence_id", ASCENDING)],
        unique=True,
        background=True
    )

    await safe_create_index(
        interaction_evidence_collection,
        [("interaction_id", ASCENDING)],
        background=True
    )

    await safe_create_index(
        interaction_audit_logs_collection,
        [("owner_user_id", ASCENDING), ("timestamp", DESCENDING)],
        background=True
    )

    await safe_create_index(
        interaction_audit_logs_collection,
        [("analysis_id", ASCENDING), ("owner_user_id", ASCENDING)],
        background=True
    )

    # -------------------------------------------------------------
    # Pharmacy Catalog, Orders & Audit Logs
    # -------------------------------------------------------------
    await safe_create_index(
        pharmacy_catalog_collection,
        [("medication_id", ASCENDING)],
        unique=True,
        background=True
    )
    await safe_create_index(
        pharmacy_catalog_collection,
        [
            ("brand_name", ASCENDING),
            ("generic_name", ASCENDING),
            ("requires_prescription", ASCENDING),
            ("price_inr", ASCENDING),
        ],
        background=True
    )
    await safe_create_index(
        pharmacy_catalog_collection,
        [("normalized_salts", ASCENDING)],
        background=True
    )
    await safe_create_index(
        pharmacy_catalog_collection,
        [("requires_prescription", ASCENDING), ("brand_name", ASCENDING)],
        background=True
    )
    await safe_create_index(
        pharmacy_catalog_collection,
        [("category", ASCENDING), ("brand_name", ASCENDING)],
        background=True
    )
    await safe_create_index(
        pharmacy_catalog_collection,
        [
            ("brand_name", TEXT),
            ("generic_name", TEXT),
            ("category", TEXT),
            ("normalized_salts", TEXT),
        ],
        background=True
    )
    await safe_create_index(
        pharmacy_orders_collection,
        [("owner_user_id", ASCENDING), ("patient_id", ASCENDING), ("created_at", DESCENDING)],
        background=True
    )
    await safe_create_index(
        pharmacy_orders_collection,
        [("order_id", ASCENDING)],
        unique=True,
        background=True
    )
    await safe_create_index(
        pharmacy_audit_logs_collection,
        [("owner_user_id", ASCENDING), ("timestamp", DESCENDING)],
        background=True
    )

    # -------------------------------------------------------------
    # Hospital Patient Sharing & Immutable Clinical Access Audit
    # -------------------------------------------------------------
    await safe_create_index(
        hospital_patient_access_collection,
        [("patient_uid", ASCENDING), ("requester_uid", ASCENDING)],
        unique=True,
        background=True
    )
    await safe_create_index(
        hospital_patient_access_collection,
        [("patient_uid", ASCENDING), ("status", ASCENDING)],
        background=True
    )
    await safe_create_index(
        clinical_access_audit_collection,
        [("patient_uid", ASCENDING), ("accessed_at", DESCENDING)],
        background=True
    )
    await safe_create_index(
        clinical_access_audit_collection,
        [("accessor_uid", ASCENDING), ("accessed_at", DESCENDING)],
        background=True
    )

    print("[DB] MongoDB indexes ensured.")

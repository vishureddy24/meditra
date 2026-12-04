import hashlib
import secrets
from datetime import datetime, timezone, timedelta
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Request
from pydantic import BaseModel

from app.database import (
    consent_records_collection,
    report_access_grants_collection,
    appointments_collection,
    get_database,
)
from app.api.auth.middleware import require_patient, CurrentUser
from app.models.consent import ConsentRecordModel, ReportAccessGrantModel
from app.services.audit_service import log_audit_event

router = APIRouter(prefix="/consent", tags=["Consent & Patient Controls"])


class GrantConsentRequest(BaseModel):
    doctor_id: str
    hospital_id: str
    appointment_id: str
    report_ids: List[str]
    permissions: List[str]  # view | download | annotate
    duration_days: int = 7
    consent_text_hash: str


@router.post("/grant", response_model=dict)
async def grant_report_access(
    data: GrantConsentRequest,
    request: Request,
    user: dict = Depends(require_patient)
):
    """
    Grants temporary, scoped report access to a doctor for a confirmed appointment.
    Creates a consent record and an operational report access grant atomically in a transaction.
    """
    # Verify appointment is confirmed
    appt = await appointments_collection().find_one({
        "id": data.appointment_id,
        "patient_id": user["uid"],
        "status": "confirmed"
    })
    if not appt:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Active confirmed appointment is required to grant report access."
        )

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=data.duration_days)

    consent_id = f"cons_{secrets.token_hex(8)}"
    grant_id = f"gnt_{secrets.token_hex(8)}"

    consent = ConsentRecordModel(
        id=consent_id,
        patient_id=user["uid"],
        doctor_id=data.doctor_id,
        hospital_id=data.hospital_id,
        appointment_id=data.appointment_id,
        report_ids=data.report_ids,
        permissions=data.permissions,
        expires_at=expires_at,
        consent_text_hash=data.consent_text_hash,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
        created_by=user["uid"]
    )

    # Operational grant (view / download / annotate permissions are separated)
    grants = []
    for perm in data.permissions:
        grant = ReportAccessGrantModel(
            id=f"gnt_{secrets.token_hex(8)}",
            patient_id=user["uid"],
            doctor_id=data.doctor_id,
            hospital_id=data.hospital_id,
            appointment_id=data.appointment_id,
            permission=perm,
            report_scope="selected",
            shared_reports=data.report_ids,
            starts_at=now,
            expires_at=expires_at,
            consent_record_id=consent_id,
            status="active"
        )
        grants.append(grant.model_dump(by_alias=True))

    db = get_database()
    client = db.client

    # Write atomically using a transaction
    async with await client.start_session() as session:
        async with session.start_transaction():
            await consent_records_collection().insert_one(
                consent.model_dump(by_alias=True), session=session
            )
            if grants:
                await report_access_grants_collection().insert_many(grants, session=session)

    await log_audit_event(
        event_type="PATIENT_CONSENT_GRANTED",
        actor_user_id=user["uid"],
        actor_role="patient",
        outcome="success",
        target_type="consent_record",
        target_id=consent_id,
        patient_id=user["uid"],
        doctor_id=data.doctor_id,
        appointment_id=data.appointment_id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent")
    )

    return {"message": "Access granted successfully.", "consent_id": consent_id}


@router.post("/revoke/{consent_id}", response_model=dict)
async def revoke_consent(
    consent_id: str,
    request: Request,
    user: dict = Depends(require_patient)
):
    """
    Revokes patient consent immediately.
    Updates the consent record and all linked report access grants atomically.
    """
    consent = await consent_records_collection().find_one({
        "id": consent_id,
        "patient_id": user["uid"],
        "status": "active"
    })
    if not consent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active consent record not found."
        )

    now = datetime.now(timezone.utc)
    db = get_database()
    client = db.client

    async with await client.start_session() as session:
        async with session.start_transaction():
            # Update consent record
            await consent_records_collection().update_one(
                {"_id": consent["_id"]},
                {
                    "$set": {
                        "status": "revoked",
                        "revoked_at": now,
                        "revoked_by": user["uid"],
                        "revocation_reason": "Patient manual revocation",
                        "updated_at": now
                    },
                    "$inc": {"version": 1}
                },
                session=session
            )
            # Update all linked operational grants
            await report_access_grants_collection().update_many(
                {"consent_record_id": consent_id, "status": "active"},
                {
                    "$set": {
                        "status": "revoked",
                        "revoked_at": now,
                        "updated_at": now
                    },
                    "$inc": {"version": 1}
                },
                session=session
            )

    await log_audit_event(
        event_type="PATIENT_CONSENT_REVOKED",
        actor_user_id=user["uid"],
        actor_role="patient",
        outcome="success",
        target_type="consent_record",
        target_id=consent_id,
        patient_id=user["uid"],
        doctor_id=consent["doctor_id"],
        appointment_id=consent["appointment_id"],
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent")
    )

    return {"message": "Consent and all associated report access grants revoked successfully."}

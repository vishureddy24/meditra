import secrets
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status, Request
from pydantic import BaseModel

from app.database import (
    appointments_collection,
    users_collection,
    hospital_members_collection,
)
from app.api.auth.middleware import require_admin, require_patient, require_doctor, CurrentUser
from app.models.appointment import AppointmentModel
from app.services.audit_service import log_audit_event

router = APIRouter(prefix="/appointments", tags=["Appointments"])


class RequestAppointmentRequest(BaseModel):
    doctor_id: str
    hospital_id: str
    scheduled_start: datetime
    scheduled_end: datetime
    reason: str


@router.post("", response_model=dict)
async def request_appointment(
    data: RequestAppointmentRequest,
    request: Request,
    user: dict = Depends(require_patient)
):
    """
    Initiates a new appointment request by a patient.
    Status starts as 'requested'. No clinical access is granted yet.
    """
    doctor = await users_collection().find_one({"uid": data.doctor_id, "role": "doctor", "doctor_verified": True})
    if not doctor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Verified doctor not found."
        )

    appointment_id = f"appt_{secrets.token_hex(8)}"
    appt = AppointmentModel(
        id=appointment_id,
        patient_id=user["uid"],
        doctor_id=data.doctor_id,
        hospital_id=data.hospital_id,
        scheduled_start=data.scheduled_start,
        scheduled_end=data.scheduled_end,
        status="requested",
        reason=data.reason
    )

    await appointments_collection().insert_one(appt.model_dump(by_alias=True))

    await log_audit_event(
        event_type="APPOINTMENT_REQUESTED",
        actor_user_id=user["uid"],
        actor_role="patient",
        outcome="success",
        target_type="appointment",
        target_id=appointment_id,
        patient_id=user["uid"],
        doctor_id=data.doctor_id,
        appointment_id=appointment_id,
        ip_address=request.client.host if request.client else None
    )

    return {"message": "Appointment requested successfully.", "appointment_id": appointment_id}


@router.post("/{appointment_id}/confirm", response_model=dict)
async def confirm_appointment(
    appointment_id: str,
    request: Request,
    user: CurrentUser
):
    """
    Confirms an appointment request.
    Authorized: The doctor assigned to the appointment or hospital staff members belonging to the hospital.
    """
    appt = await appointments_collection().find_one({"id": appointment_id, "status": "requested"})
    if not appt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Requested appointment not found."
        )

    # Authorization Check
    authorized = False
    if user.get("role") == "doctor" and appt["doctor_id"] == user["uid"]:
        authorized = True
    elif user.get("role") == "hospital_staff":
        staff_membership = await hospital_members_collection().find_one({
            "hospital_id": appt["hospital_id"],
            "user_id": user["uid"],
            "status": "active"
        })
        if staff_membership:
            authorized = True
    elif user.get("role") == "admin":
        authorized = True

    if not authorized:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to confirm this appointment."
        )

    now = datetime.now(timezone.utc)
    await appointments_collection().update_one(
        {"_id": appt["_id"]},
        {
            "$set": {
                "status": "confirmed",
                "updated_at": now
            },
            "$inc": {"version": 1}
        }
    )

    await log_audit_event(
        event_type="APPOINTMENT_CONFIRMED",
        actor_user_id=user["uid"],
        actor_role=user.get("role", "doctor"),
        outcome="success",
        target_type="appointment",
        target_id=appointment_id,
        patient_id=appt["patient_id"],
        doctor_id=appt["doctor_id"],
        appointment_id=appointment_id,
        ip_address=request.client.host if request.client else None
    )

    return {"message": "Appointment confirmed."}


@router.post("/{appointment_id}/reject", response_model=dict)
async def reject_appointment(
    appointment_id: str,
    request: Request,
    user: CurrentUser
):
    """
    Rejects a pending appointment.
    """
    appt = await appointments_collection().find_one({"id": appointment_id, "status": "requested"})
    if not appt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Requested appointment not found."
        )

    # Authorization
    authorized = False
    if user.get("role") == "doctor" and appt["doctor_id"] == user["uid"]:
        authorized = True
    elif user.get("role") == "hospital_staff":
        staff_membership = await hospital_members_collection().find_one({
            "hospital_id": appt["hospital_id"],
            "user_id": user["uid"],
            "status": "active"
        })
        if staff_membership:
            authorized = True
    elif user.get("role") == "admin":
        authorized = True

    if not authorized:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to reject this appointment."
        )

    now = datetime.now(timezone.utc)
    await appointments_collection().update_one(
        {"_id": appt["_id"]},
        {
            "$set": {
                "status": "rejected",
                "updated_at": now
            },
            "$inc": {"version": 1}
        }
    )

    await log_audit_event(
        event_type="APPOINTMENT_REJECTED",
        actor_user_id=user["uid"],
        actor_role=user.get("role", "doctor"),
        outcome="success",
        target_type="appointment",
        target_id=appointment_id,
        patient_id=appt["patient_id"],
        doctor_id=appt["doctor_id"],
        appointment_id=appointment_id,
        ip_address=request.client.host if request.client else None
    )

    return {"message": "Appointment rejected."}


@router.post("/{appointment_id}/cancel", response_model=dict)
async def cancel_appointment(
    appointment_id: str,
    request: Request,
    user: CurrentUser
):
    """
    Cancels an appointment. Valid for patient (own appt) or doctor/staff.
    """
    appt = await appointments_collection().find_one({"id": appointment_id})
    if not appt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found."
        )

    # Authorization
    authorized = False
    if appt["patient_id"] == user["uid"]:
        authorized = True
    elif user.get("role") == "doctor" and appt["doctor_id"] == user["uid"]:
        authorized = True
    elif user.get("role") == "hospital_staff":
        staff_membership = await hospital_members_collection().find_one({
            "hospital_id": appt["hospital_id"],
            "user_id": user["uid"],
            "status": "active"
        })
        if staff_membership:
            authorized = True
    elif user.get("role") == "admin":
        authorized = True

    if not authorized:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to cancel this appointment."
        )

    now = datetime.now(timezone.utc)
    await appointments_collection().update_one(
        {"_id": appt["_id"]},
        {
            "$set": {
                "status": "cancelled",
                "updated_at": now
            },
            "$inc": {"version": 1}
        }
    )

    # Revoke any operational access grants associated with this appointment
    from app.database import report_access_grants_collection, consent_records_collection
    await report_access_grants_collection().update_many(
        {"appointment_id": appointment_id, "status": "active"},
        {"$set": {"status": "revoked", "revoked_at": now}}
    )
    await consent_records_collection().update_many(
        {"appointment_id": appointment_id, "status": "active"},
        {"$set": {"status": "revoked", "revoked_at": now}}
    )

    await log_audit_event(
        event_type="APPOINTMENT_CANCELLED",
        actor_user_id=user["uid"],
        actor_role=user.get("role", "patient"),
        outcome="success",
        target_type="appointment",
        target_id=appointment_id,
        patient_id=appt["patient_id"],
        doctor_id=appt["doctor_id"],
        appointment_id=appointment_id,
        ip_address=request.client.host if request.client else None
    )

    return {"message": "Appointment cancelled and access grants revoked successfully."}

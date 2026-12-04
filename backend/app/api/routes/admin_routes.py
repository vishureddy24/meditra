from datetime import datetime, timezone, timedelta
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Request, Response
from pydantic import BaseModel, EmailStr
import jwt

from app.config import get_settings
from app.api.auth.middleware import require_admin, check_rate_limit
from app.database import (
    users_collection,
    audit_logs_collection,
    doctor_applications_collection,
)
from app.services.otp_service import create_otp, verify_otp
from app.services.session_service import revoke_all_sessions
from app.services.audit_service import log_audit_event

router = APIRouter(prefix="/admin", tags=["admin"])


class OTPRequest(BaseModel):
    email: EmailStr


class OTPVerifyRequest(BaseModel):
    email: EmailStr
    otp: str


class StatusUpdateResponse(BaseModel):
    uid: str
    status: str
    message: str


class ApplicationReviewRequest(BaseModel):
    status: str  # approved | rejected
    rejection_reason: Optional[str] = None
    document_status: str  # approved | rejected


@router.post("/request-otp", summary="Request admin passwordless login code")
async def request_otp(data: OTPRequest, request: Request):
    """
    Initiates the administrator secure OTP flow.
    To prevent user enumeration, it always returns a success response.
    """
    settings = get_settings()
    email_clean = data.email.strip().lower()
    ip = request.client.host if request.client else None

    # Enforce rate limit on OTP requests
    await check_rate_limit(f"rate:otp_req:{ip}", limit=5, window_seconds=300)
    
    if email_clean == settings.admin_email.lower():
        ua = request.headers.get("user-agent")
        await create_otp(email_clean, ip_address=ip, user_agent=ua)
        await log_audit_event(
            event_type="ADMIN_OTP_REQUESTED",
            actor_user_id="admin",
            actor_role="admin",
            outcome="success",
            ip_address=ip,
            user_agent=ua
        )
        
    return {"message": "If eligible, a verification code has been sent."}


@router.post("/resend-otp", summary="Resend admin login code")
async def resend_otp(data: OTPRequest, request: Request):
    return await request_otp(data, request)


@router.post("/verify-otp", summary="Verify OTP and establish HttpOnly admin session")
async def verify_admin_otp(data: OTPVerifyRequest, response: Response, request: Request):
    """
    Verifies the admin OTP code.
    If valid, sets an HttpOnly Secure session cookie and returns admin details.
    """
    settings = get_settings()
    email_clean = data.email.strip().lower()
    ip = request.client.host if request.client else None

    # Enforce rate limit on verification attempts
    await check_rate_limit(f"rate:otp_verify:{ip}", limit=5, window_seconds=300)
    
    if email_clean != settings.admin_email.lower():
        await log_audit_event(
            event_type="ADMIN_OTP_VERIFICATION_FAILED",
            actor_user_id="anonymous",
            actor_role="anonymous",
            outcome="failure",
            ip_address=ip,
            user_agent=request.headers.get("User-Agent")
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or verification code."
        )
        
    success = await verify_otp(email_clean, data.otp)
    if not success:
        await log_audit_event(
            event_type="ADMIN_OTP_VERIFICATION_FAILED",
            actor_user_id="admin",
            actor_role="admin",
            outcome="failure",
            ip_address=ip,
            user_agent=request.headers.get("User-Agent")
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or verification code."
        )
        
    # Generate admin JWT
    payload = {
        "email": email_clean,
        "role": "admin",
        "exp": datetime.now(timezone.utc) + timedelta(hours=2)
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm="HS256")
    
    # Set HttpOnly, Secure, SameSite Lax Cookie
    response.set_cookie(
        key="admin_session",
        value=token,
        httponly=True,
        secure=True,
        samesite="lax",
        path="/",
        max_age=7200
    )
    
    await log_audit_event(
        event_type="ADMIN_LOGIN",
        actor_user_id="admin",
        actor_role="admin",
        outcome="success",
        ip_address=ip,
        user_agent=request.headers.get("User-Agent")
    )
    
    return {
        "access_token": token,
        "user": {
            "uid": "admin",
            "email": email_clean,
            "role": "admin",
            "display_name": "MediTra Admin",
            "username": "admin",
            "username_normalized": "admin",
            "public_profile_id": "admin",
            "status": "active",
            "email_verified": True
        }
    }


@router.post("/logout", summary="Logs out the administrator")
async def logout_admin(response: Response, request: Request):
    response.delete_cookie(key="admin_session", path="/")
    await log_audit_event(
        event_type="ADMIN_LOGOUT",
        actor_user_id="admin",
        actor_role="admin",
        outcome="success",
        ip_address=request.client.host if request.client else None
    )
    return {"message": "Admin session terminated."}


# ─── Doctor Management ────────────────────────────────────────────────────────

@router.get("/doctors", response_model=List[dict])
async def list_doctors(admin: dict = Depends(require_admin)):
    users = await users_collection().find({"role": "doctor"}).to_list(length=100)
    for u in users:
        u["_id"] = str(u["_id"])
    return users


@router.get("/doctor-applications", response_model=List[dict])
async def list_doctor_applications(admin: dict = Depends(require_admin)):
    """
    Lists all doctor applications awaiting review.
    """
    apps = await doctor_applications_collection().find({"status": "pending"}).to_list(length=100)
    for a in apps:
        a["_id"] = str(a["_id"])
    return apps


@router.post("/doctor-applications/{application_id}/review", response_model=dict)
async def review_doctor_application(
    application_id: str,
    data: ApplicationReviewRequest,
    request: Request,
    admin: dict = Depends(require_admin)
):
    """
    Approves or rejects a pending doctor application.
    If approved, promotes user to 'doctor' role, sets 'doctor_verified = True' and 'status = active'.
    If rejected, flips application status to 'rejected' (does NOT suspend user's patient account).
    """
    app_doc = await doctor_applications_collection().find_one({"id": application_id, "status": "pending"})
    if not app_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor application not found or already reviewed."
        )

    now = datetime.now(timezone.utc)
    user_id = app_doc["user_id"]

    if data.status == "approved":
        # Atomically promote user details to active verified doctor
        await users_collection().update_one(
            {"uid": user_id},
            {
                "$set": {
                    "role": "doctor",
                    "doctor_verified": True,
                    "status": "active",
                    "verified_by": admin["uid"],
                    "verified_at": now,
                    "updated_at": now
                }
            }
        )

        # Update application status
        await doctor_applications_collection().update_one(
            {"_id": app_doc["_id"]},
            {
                "$set": {
                    "status": "approved",
                    "document_status": data.document_status,
                    "reviewed_by": admin["uid"],
                    "reviewed_at": now,
                    "updated_at": now
                },
                "$inc": {"version": 1}
            }
        )

        await log_audit_event(
            event_type="DOCTOR_APPLICATION_APPROVED",
            actor_user_id=admin["uid"],
            actor_role="admin",
            outcome="success",
            target_type="doctor_application",
            target_id=application_id,
            doctor_id=user_id,
            ip_address=request.client.host if request.client else None
        )
    else:
        # Rejection only flags application, user remains active patient
        await doctor_applications_collection().update_one(
            {"_id": app_doc["_id"]},
            {
                "$set": {
                    "status": "rejected",
                    "document_status": data.document_status,
                    "rejection_reason": data.rejection_reason,
                    "reviewed_by": admin["uid"],
                    "reviewed_at": now,
                    "updated_at": now
                },
                "$inc": {"version": 1}
            }
        )

        await log_audit_event(
            event_type="DOCTOR_APPLICATION_REJECTED",
            actor_user_id=admin["uid"],
            actor_role="admin",
            outcome="success",
            target_type="doctor_application",
            target_id=application_id,
            doctor_id=user_id,
            ip_address=request.client.host if request.client else None
        )

    return {"message": f"Doctor application reviewed: {data.status}."}


@router.patch("/doctors/{doctor_id}/suspend", response_model=StatusUpdateResponse)
async def suspend_doctor(doctor_id: str, request: Request, admin: dict = Depends(require_admin)):
    """
    Suspends a verified doctor account, immediately revoking active sessions.
    """
    result = await users_collection().find_one_and_update(
        {"uid": doctor_id, "role": "doctor"},
        {"$set": {"status": "suspended", "updated_at": datetime.now(timezone.utc)}},
        return_document=True
    )
    if not result:
        raise HTTPException(status_code=404, detail="Doctor account not found.")

    # Revoke sessions server-side
    await revoke_all_sessions(doctor_id)

    await log_audit_event(
        event_type="DOCTOR_SUSPENSION",
        actor_user_id=admin["uid"],
        actor_role="admin",
        outcome="success",
        target_type="user",
        target_id=doctor_id,
        doctor_id=doctor_id,
        ip_address=request.client.host if request.client else None
    )

    return {
        "uid": doctor_id,
        "status": "suspended",
        "message": "Doctor account suspended and sessions revoked."
    }


# ─── System Audit Logs ────────────────────────────────────────────────────────

@router.get("/audit-logs", response_model=List[dict])
async def list_audit_logs(admin: dict = Depends(require_admin)):
    logs = await audit_logs_collection().find().sort("timestamp", -1).to_list(length=200)
    for l in logs:
        l["_id"] = str(l["_id"])
        if "timestamp" in l and l["timestamp"]:
            l["timestamp"] = l["timestamp"].isoformat()
    return logs


# ─── Patient Management CRUD ──────────────────────────────────────────────────

from app.schemas.user import (
    AdminCreatePatientRequest,
    AdminUpdatePatientRequest,
    PatientUserDetailResponse,
    PatientListResponse,
)
from app.services.user_service import (
    list_patient_users,
    get_patient_user_details,
    create_patient_user_admin,
    update_patient_user_admin,
    delete_patient_user_admin,
    suspend_patient_user_admin,
)


@router.get(
    "/patients",
    response_model=PatientListResponse,
    summary="List all patient users with search and pagination",
)
async def list_patients(
    search: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
    admin: dict = Depends(require_admin)
):
    result = await list_patient_users(search=search, skip=skip, limit=limit)
    return PatientListResponse(**result)


@router.get(
    "/patients/{patient_id}",
    response_model=PatientUserDetailResponse,
    summary="Get patient user and medical profile details",
)
async def get_patient(patient_id: str, admin: dict = Depends(require_admin)):
    patient = await get_patient_user_details(patient_id)
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient user not found.",
        )
    return PatientUserDetailResponse(**patient)


@router.post(
    "/patients",
    response_model=PatientUserDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new patient user account and profile",
)
async def create_patient(
    data: AdminCreatePatientRequest,
    request: Request,
    admin: dict = Depends(require_admin)
):
    patient = await create_patient_user_admin(data.model_dump())
    await log_audit_event(
        event_type="PATIENT_USER_CREATED",
        actor_user_id=admin["uid"],
        actor_role="admin",
        outcome="success",
        target_type="user",
        target_id=patient["uid"],
        ip_address=request.client.host if request.client else None
    )
    return PatientUserDetailResponse(**patient)


@router.put(
    "/patients/{patient_id}",
    response_model=PatientUserDetailResponse,
    summary="Update patient user account and medical profile",
)
@router.patch(
    "/patients/{patient_id}",
    response_model=PatientUserDetailResponse,
    summary="Partially update patient user account and medical profile",
)
async def update_patient(
    patient_id: str,
    data: AdminUpdatePatientRequest,
    request: Request,
    admin: dict = Depends(require_admin)
):
    patient = await update_patient_user_admin(patient_id, data.model_dump())
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient user not found.",
        )
    await log_audit_event(
        event_type="PATIENT_USER_UPDATED",
        actor_user_id=admin["uid"],
        actor_role="admin",
        outcome="success",
        target_type="user",
        target_id=patient_id,
        ip_address=request.client.host if request.client else None
    )
    return PatientUserDetailResponse(**patient)


@router.delete(
    "/patients/{patient_id}",
    response_model=StatusUpdateResponse,
    summary="Delete patient user, medical profile, reports, and sessions",
)
async def delete_patient(
    patient_id: str,
    request: Request,
    admin: dict = Depends(require_admin)
):
    deleted = await delete_patient_user_admin(patient_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient user not found or already deleted.",
        )
    await log_audit_event(
        event_type="PATIENT_USER_DELETED",
        actor_user_id=admin["uid"],
        actor_role="admin",
        outcome="success",
        target_type="user",
        target_id=patient_id,
        ip_address=request.client.host if request.client else None
    )
    return StatusUpdateResponse(
        uid=patient_id,
        status="deleted",
        message="Patient user, profile, reports, and sessions successfully deleted."
    )


@router.patch(
    "/patients/{patient_id}/suspend",
    response_model=StatusUpdateResponse,
    summary="Suspend or reactivate a patient user account",
)
async def suspend_patient(
    patient_id: str,
    request: Request,
    admin: dict = Depends(require_admin)
):
    patient = await get_patient_user_details(patient_id)
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient user not found.",
        )

    current_status = patient.get("status", "active")
    should_suspend = current_status != "suspended"
    updated = await suspend_patient_user_admin(patient_id, suspend=should_suspend)

    await log_audit_event(
        event_type="PATIENT_USER_SUSPENDED" if should_suspend else "PATIENT_USER_REACTIVATED",
        actor_user_id=admin["uid"],
        actor_role="admin",
        outcome="success",
        target_type="user",
        target_id=patient_id,
        ip_address=request.client.host if request.client else None
    )

    return StatusUpdateResponse(
        uid=patient_id,
        status=updated["status"] if updated else "unknown",
        message="Patient user account suspended and active sessions revoked." if should_suspend else "Patient user account reactivated."
    )


from datetime import datetime, timezone, timedelta
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Request
from pydantic import BaseModel
from bson import ObjectId

from app.api.auth.middleware import get_current_user, require_doctor, require_patient
from app.database.collections import users_collection, patient_doctor_access_collection
from app.api.routes.admin_routes import log_audit_event
from app.models.access import PatientDoctorAccessModel

router = APIRouter(prefix="/access", tags=["access"])


class ApproveRequest(BaseModel):
    duration_days: Optional[int] = None  # None/0 means until revoked, otherwise 7, 30, 90, etc.


class AccessResponse(BaseModel):
    id: str
    patient_id: str
    patient_name: Optional[str] = None
    patient_username: Optional[str] = None
    patient_public_id: Optional[str] = None
    doctor_id: str
    doctor_name: Optional[str] = None
    status: str
    access_type: str
    requested_at: str
    approved_at: Optional[str] = None
    expires_at: Optional[str] = None
    created_at: str


# Helper to fetch doctor/patient details and format responses
async def format_access_doc(doc: dict) -> dict:
    patient = await users_collection().find_one({"uid": doc["patient_id"]})
    doctor = await users_collection().find_one({"uid": doc["doctor_id"]})
    
    return {
        "id": str(doc["_id"]),
        "patient_id": doc["patient_id"],
        "patient_name": patient.get("display_name") if patient else "Unknown Patient",
        "patient_username": patient.get("username") if patient else None,
        "patient_public_id": patient.get("public_profile_id") if patient else None,
        "doctor_id": doc["doctor_id"],
        "doctor_name": doctor.get("display_name") if doctor else "Unknown Doctor",
        "status": doc["status"],
        "access_type": doc.get("access_type", "full"),
        "requested_at": doc["requested_at"].isoformat() if isinstance(doc.get("requested_at"), datetime) else str(doc.get("requested_at")),
        "approved_at": doc["approved_at"].isoformat() if isinstance(doc.get("approved_at"), datetime) else None,
        "expires_at": doc["expires_at"].isoformat() if isinstance(doc.get("expires_at"), datetime) else None,
        "created_at": doc["created_at"].isoformat() if isinstance(doc.get("created_at"), datetime) else str(doc.get("created_at")),
    }


@router.post("/request/{patient_identifier}", summary="Doctor requests access to a patient profile")
async def request_access(patient_identifier: str, request: Request, doctor: dict = Depends(require_doctor)):
    """
    Called by a verified doctor to request clinical access to a patient's records.
    The patient identifier can be their username or their public_profile_id.
    """
    # Force check doctor is verified
    if doctor.get("status") != "verified":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Doctor profile pending verification. Access denied."
        )

    # 1. Resolve patient
    patient = await users_collection().find_one({
        "$or": [
            {"username_normalized": patient_identifier.lower()},
            {"public_profile_id": patient_identifier}
        ],
        "role": "patient"
    })
    
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found with the provided identifier."
        )

    patient_uid = patient["uid"]
    doctor_uid = doctor["uid"]
    now = datetime.now(timezone.utc)

    # 2. Check if a relationship already exists
    existing = await patient_doctor_access_collection().find_one({
        "patient_id": patient_uid,
        "doctor_id": doctor_uid
    })

    if existing:
        current_status = existing.get("status")
        if current_status in ("pending", "active"):
            return {
                "message": f"An access request is already {current_status}.",
                "access": await format_access_doc(existing)
            }
        
        # Re-request if rejected, revoked or expired
        await patient_doctor_access_collection().update_one(
            {"_id": existing["_id"]},
            {
                "$set": {
                    "status": "pending",
                    "requested_at": now,
                    "approved_at": None,
                    "revoked_at": None,
                    "rejected_at": None,
                    "expires_at": None,
                    "updated_at": now
                }
            }
        )
        updated = await patient_doctor_access_collection().find_one({"_id": existing["_id"]})
        await log_audit_event(doctor_uid, "doctor", "PATIENT_ACCESS_REQUESTED", patient_id=patient_uid, resource_type="access_request", resource_id=str(existing["_id"]), request=request)
        return {
            "message": "Access request re-submitted successfully.",
            "access": await format_access_doc(updated)
        }

    # 3. Create new request
    access_model = PatientDoctorAccessModel(
        patient_id=patient_uid,
        doctor_id=doctor_uid,
        status="pending",
        access_type="full",
        requested_at=now,
        created_at=now,
        updated_at=now
    )
    
    result = await patient_doctor_access_collection().insert_one(access_model.model_dump())
    new_doc = await patient_doctor_access_collection().find_one({"_id": result.inserted_id})
    
    await log_audit_event(doctor_uid, "doctor", "PATIENT_ACCESS_REQUESTED", patient_id=patient_uid, resource_type="access_request", resource_id=str(result.inserted_id), request=request)
    
    return {
        "message": "Access request submitted successfully.",
        "access": await format_access_doc(new_doc)
    }


@router.get("/requests", response_model=List[AccessResponse])
async def list_requests(user: dict = Depends(get_current_user)):
    """Lists access requests related to the logged-in user (doctor or patient)."""
    uid = user["uid"]
    role = user.get("role")
    
    if role == "doctor":
        query = {"doctor_id": uid}
    elif role == "patient":
        query = {"patient_id": uid}
    else:
        # Admins don't have access requests
        return []
        
    docs = await patient_doctor_access_collection().find(query).sort("created_at", -1).to_list(length=100)
    return [await format_access_doc(d) for d in docs]


@router.post("/{access_id}/approve", summary="Patient approves access request")
async def approve_access(access_id: str, data: ApproveRequest, request: Request, patient: dict = Depends(require_patient)):
    """Called by the patient to approve a pending doctor request."""
    try:
        obj_id = ObjectId(access_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid access ID format.")
        
    access = await patient_doctor_access_collection().find_one({
        "_id": obj_id,
        "patient_id": patient["uid"]
    })
    
    if not access:
        raise HTTPException(status_code=404, detail="Access request not found.")
        
    now = datetime.now(timezone.utc)
    expires_at = None
    if data.duration_days and data.duration_days > 0:
        expires_at = now + timedelta(days=data.duration_days)
        
    await patient_doctor_access_collection().update_one(
        {"_id": obj_id},
        {
            "$set": {
                "status": "active",
                "approved_at": now,
                "expires_at": expires_at,
                "updated_at": now
            }
        }
    )
    
    await log_audit_event(patient["uid"], "patient", "PATIENT_ACCESS_APPROVED", patient_id=patient["uid"], resource_type="access_request", resource_id=access_id, request=request)
    return {"message": "Access request approved successfully."}


@router.post("/{access_id}/reject", summary="Patient rejects access request")
async def reject_access(access_id: str, request: Request, patient: dict = Depends(require_patient)):
    """Called by the patient to reject a doctor request."""
    try:
        obj_id = ObjectId(access_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid access ID format.")
        
    access = await patient_doctor_access_collection().find_one({
        "_id": obj_id,
        "patient_id": patient["uid"]
    })
    
    if not access:
        raise HTTPException(status_code=404, detail="Access request not found.")
        
    now = datetime.now(timezone.utc)
    await patient_doctor_access_collection().update_one(
        {"_id": obj_id},
        {
            "$set": {
                "status": "rejected",
                "rejected_at": now,
                "updated_at": now
            }
        }
    )
    
    await log_audit_event(patient["uid"], "patient", "PATIENT_ACCESS_REJECTED", patient_id=patient["uid"], resource_type="access_request", resource_id=access_id, request=request)
    return {"message": "Access request rejected."}


@router.delete("/{access_id}", summary="Patient revokes doctor access")
async def revoke_access(access_id: str, request: Request, user: dict = Depends(get_current_user)):
    """
    Terminates doctor access.
    Can be called by patients (to revoke access) or doctors (to cancel request/relationship).
    """
    try:
        obj_id = ObjectId(access_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid access ID format.")
        
    uid = user["uid"]
    
    # Query must match the user either as patient or doctor
    access = await patient_doctor_access_collection().find_one({
        "_id": obj_id,
        "$or": [{"patient_id": uid}, {"doctor_id": uid}]
    })
    
    if not access:
        raise HTTPException(status_code=404, detail="Access record not found.")
        
    now = datetime.now(timezone.utc)
    await patient_doctor_access_collection().update_one(
        {"_id": obj_id},
        {
            "$set": {
                "status": "revoked",
                "revoked_at": now,
                "updated_at": now
            }
        }
    )
    
    # Audit log
    actor_role = user.get("role", "patient")
    action = "PATIENT_ACCESS_REVOKED" if actor_role == "patient" else "DOCTOR_ACCESS_CANCELLED"
    await log_audit_event(uid, actor_role, action, patient_id=access["patient_id"], resource_type="access_record", resource_id=access_id, request=request)
    
    return {"message": "Access authorization revoked/cancelled successfully."}


@router.get("/active", response_model=List[AccessResponse])
async def list_active_access(user: dict = Depends(get_current_user)):
    """Lists currently active authorized relationships."""
    uid = user["uid"]
    role = user.get("role")
    now = datetime.now(timezone.utc)
    
    if role == "doctor":
        query = {"doctor_id": uid, "status": "active"}
    elif role == "patient":
        query = {"patient_id": uid, "status": "active"}
    else:
        return []
        
    docs = await patient_doctor_access_collection().find(query).to_list(length=100)
    
    # Filter expired ones in-place and format
    active_formatted = []
    for d in docs:
        if d.get("expires_at") and d["expires_at"].replace(tzinfo=timezone.utc) < now:
            # Update expired in background
            await patient_doctor_access_collection().update_one(
                {"_id": d["_id"]},
                {"$set": {"status": "expired", "updated_at": now}}
            )
            continue
        active_formatted.append(await format_access_doc(d))
        
    return active_formatted

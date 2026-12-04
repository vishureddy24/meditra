import secrets
from datetime import datetime, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Request
from pydantic import BaseModel

from app.database import (
    hospitals_collection,
    hospital_members_collection,
    users_collection,
)
from app.api.auth.middleware import require_admin, require_hospital_staff, CurrentUser
from app.models.hospital import HospitalModel, HospitalMemberModel
from app.services.audit_service import log_audit_event

router = APIRouter(prefix="/hospitals", tags=["Hospitals"])


class CreateHospitalRequest(BaseModel):
    name: str
    registration_details: str
    address: str


class ApplyMemberRequest(BaseModel):
    role: str  # doctor | staff


@router.post("", response_model=dict)
async def create_hospital(
    data: CreateHospitalRequest,
    request: Request,
    admin: dict = Depends(require_admin)
):
    """
    Creates a new hospital entity. Only administrators can perform this action.
    """
    name_normalized = data.name.strip().lower()
    
    # Check duplicate
    existing = await hospitals_collection().find_one({"name_normalized": name_normalized})
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Hospital name is already registered."
        )

    hospital_id = f"hosp_{secrets.token_hex(8)}"
    hospital = HospitalModel(
        id=hospital_id,
        name=data.name,
        name_normalized=name_normalized,
        registration_details=data.registration_details,
        address=data.address
    )
    
    await hospitals_collection().insert_one(hospital.model_dump(by_alias=True))
    
    await log_audit_event(
        event_type="HOSPITAL_CREATION",
        actor_user_id=admin["uid"],
        actor_role="admin",
        outcome="success",
        target_type="hospital",
        target_id=hospital_id,
        ip_address=request.client.host if request.client else None
    )

    return {"message": "Hospital registered successfully.", "hospital_id": hospital_id}


@router.post("/{hospital_id}/members/apply", response_model=dict)
async def apply_hospital_membership(
    hospital_id: str,
    data: ApplyMemberRequest,
    request: Request,
    user: CurrentUser
):
    """
    Applies for membership at a hospital. Status remains pending.
    """
    hospital = await hospitals_collection().find_one({"id": hospital_id, "status": "active"})
    if not hospital:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active hospital not found."
        )

    # Check if already a member or pending
    existing = await hospital_members_collection().find_one({
        "hospital_id": hospital_id,
        "user_id": user["uid"]
    })
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already applied or are a member of this hospital."
        )

    member_id = f"mem_{secrets.token_hex(8)}"
    member = HospitalMemberModel(
        id=member_id,
        hospital_id=hospital_id,
        user_id=user["uid"],
        role=data.role,
        status="pending"
    )

    await hospital_members_collection().insert_one(member.model_dump(by_alias=True))

    await log_audit_event(
        event_type="HOSPITAL_MEMBERSHIP_APPLIED",
        actor_user_id=user["uid"],
        actor_role=user.get("role", "patient"),
        outcome="success",
        target_type="hospital_membership",
        target_id=member_id,
        ip_address=request.client.host if request.client else None
    )

    return {"message": "Hospital membership application submitted successfully.", "membership_id": member_id}


@router.post("/{hospital_id}/members/{user_id}/approve", response_model=dict)
async def approve_hospital_membership(
    hospital_id: str,
    user_id: str,
    request: Request,
    reviewer: dict = Depends(require_hospital_staff)
):
    """
    Approves a member application. Only active hospital admins or platform admins can approve.
    """
    # Verify reviewer is authorized for this hospital (if they are staff role, they must belong to this hospital)
    if reviewer.get("role") == "hospital_staff":
        rev_membership = await hospital_members_collection().find_one({
            "hospital_id": hospital_id,
            "user_id": reviewer["uid"],
            "role": "admin",
            "status": "active"
        })
        if not rev_membership:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You must be an active admin member of this hospital to approve applications."
            )

    member = await hospital_members_collection().find_one({
        "hospital_id": hospital_id,
        "user_id": user_id,
        "status": "pending"
    })
    if not member:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pending membership application not found."
        )

    now = datetime.now(timezone.utc)
    await hospital_members_collection().update_one(
        {"_id": member["_id"]},
        {
            "$set": {
                "status": "active",
                "approved_by": reviewer["uid"],
                "approved_at": now,
                "updated_at": now
            },
            "$inc": {"version": 1}
        }
    )

    # Sync role mapping to user collection if user role matches membership role
    target_user = await users_collection().find_one({"uid": user_id})
    if target_user and target_user.get("role") == "patient":
        # Keep their role, but if they applied as staff we promote them to hospital_staff
        if member["role"] == "staff":
            await users_collection().update_one(
                {"uid": user_id},
                {"$set": {"role": "hospital_staff", "updated_at": now}}
            )

    await log_audit_event(
        event_type="HOSPITAL_MEMBERSHIP_APPROVED",
        actor_user_id=reviewer["uid"],
        actor_role=reviewer.get("role", "hospital_staff"),
        outcome="success",
        target_type="hospital_membership",
        target_id=member["id"],
        doctor_id=user_id if member["role"] == "doctor" else None,
        ip_address=request.client.host if request.client else None
    )

    return {"message": "Membership application approved successfully."}

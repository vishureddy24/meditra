"""
/profile endpoints — patient profile CRUD.
"""

from fastapi import APIRouter, HTTPException, status
from app.api.auth import CurrentUser
from app.schemas import (
    PatientProfileResponse,
    CreateProfileRequest,
    UpdateProfileRequest,
    MessageResponse,
)
from app.services import (
    get_patient_profile,
    create_or_update_profile,
    update_profile,
    delete_patient_profile,
)

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("", response_model=PatientProfileResponse, summary="Get patient profile")
async def get_profile(current_user: CurrentUser):
    uid = current_user["uid"]
    profile = await get_patient_profile(uid)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient profile not found.",
        )
    return PatientProfileResponse(**profile.model_dump())


@router.post(
    "",
    response_model=PatientProfileResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create or replace patient profile",
)
async def create_profile(data: CreateProfileRequest, current_user: CurrentUser):
    uid = current_user["uid"]
    profile = await create_or_update_profile(uid, data)
    return PatientProfileResponse(**profile.model_dump())


@router.patch("", response_model=PatientProfileResponse, summary="Partially update profile")
async def patch_profile(data: UpdateProfileRequest, current_user: CurrentUser):
    uid = current_user["uid"]
    profile = await update_profile(uid, data)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient profile not found.",
        )
    return PatientProfileResponse(**profile.model_dump())


@router.delete("", response_model=MessageResponse, summary="Delete patient profile")
async def delete_profile(current_user: CurrentUser):
    uid = current_user["uid"]
    deleted = await delete_patient_profile(uid)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient profile not found or already deleted.",
        )
    return MessageResponse(message="Patient profile successfully deleted.")


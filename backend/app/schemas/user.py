from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr


# ─── Response ─────────────────────────────────────────────────────────────────

class UserResponse(BaseModel):
    uid: str
    email: Optional[str] = None
    phone_number: Optional[str] = None
    display_name: Optional[str] = None
    photo_url: Optional[str] = None
    email_verified: bool
    provider: str
    is_active: bool
    role: str
    username: Optional[str] = None
    username_normalized: Optional[str] = None
    public_profile_id: Optional[str] = None
    patient_slug: Optional[str] = None
    status: str
    created_at: datetime
    last_login_at: datetime


# ─── Profile schemas ──────────────────────────────────────────────────────────

class CreateProfileRequest(BaseModel):
    full_name: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    blood_group: Optional[str] = None
    allergies: list[str] = []
    chronic_conditions: list[str] = []
    emergency_contact: Optional[str] = None


class UpdateProfileRequest(BaseModel):
    full_name: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    blood_group: Optional[str] = None
    allergies: Optional[list[str]] = None
    chronic_conditions: Optional[list[str]] = None
    emergency_contact: Optional[str] = None


class PatientProfileResponse(BaseModel):
    uid: str
    full_name: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    blood_group: Optional[str] = None
    allergies: list[str]
    chronic_conditions: list[str]
    emergency_contact: Optional[str] = None
    patient_slug: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# ─── Admin Patient Management Schemas ──────────────────────────────────────────

class AdminCreatePatientRequest(BaseModel):
    email: EmailStr
    display_name: str
    phone_number: Optional[str] = None
    full_name: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    blood_group: Optional[str] = None
    allergies: list[str] = []
    chronic_conditions: list[str] = []
    emergency_contact: Optional[str] = None


class AdminUpdatePatientRequest(BaseModel):
    email: Optional[EmailStr] = None
    display_name: Optional[str] = None
    phone_number: Optional[str] = None
    status: Optional[str] = None  # active | suspended
    full_name: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    blood_group: Optional[str] = None
    allergies: Optional[list[str]] = None
    chronic_conditions: Optional[list[str]] = None
    emergency_contact: Optional[str] = None


class PatientUserDetailResponse(BaseModel):
    uid: str
    email: Optional[str] = None
    phone_number: Optional[str] = None
    display_name: Optional[str] = None
    photo_url: Optional[str] = None
    role: str = "patient"
    status: str = "active"
    username: Optional[str] = None
    public_profile_id: Optional[str] = None
    created_at: datetime
    last_login_at: datetime
    profile: Optional[PatientProfileResponse] = None
    report_count: int = 0


class PatientListResponse(BaseModel):
    patients: list[PatientUserDetailResponse]
    total: int


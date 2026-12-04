from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field


class UserModel(BaseModel):
    """Stored in the `users` collection."""

    uid: str
    email: Optional[str] = None
    email_normalized: Optional[str] = None
    phone_number: Optional[str] = None
    phone_normalized: Optional[str] = None
    display_name: Optional[str] = None
    photo_url: Optional[str] = None
    email_verified: bool = False
    provider: str = "password"          # password | google.com | phone
    auth_provider_id: Optional[str] = None
    role: str = "patient"               # admin | patient | doctor | hospital_staff | hospital_admin | hospital_management | clinician
    status: str = "active"              # active | suspended | rejected
    is_active: bool = True
    doctor_verified: bool = False
    mfa_required: bool = False
    username: Optional[str] = None
    username_normalized: Optional[str] = None
    public_profile_id: Optional[str] = None
    patient_slug: Optional[str] = None
    authorized_hospitals: list[str] = Field(default_factory=list)
    authorized_clinicians: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_login_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    version: int = 1

    model_config = {"populate_by_name": True}

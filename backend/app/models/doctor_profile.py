from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field


class DoctorProfileModel(BaseModel):
    """Stored in the `doctor_profiles` collection."""

    uid: str
    name: str
    email: str
    phone: Optional[str] = None
    specialization: str
    license_number: str
    hospital: str
    photo_url: Optional[str] = None
    bio: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = {"populate_by_name": True}

from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field


class PatientProfileModel(BaseModel):
    """Stored in the `patient_profiles` collection."""

    uid: str
    full_name: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None          # male | female | non-binary | prefer-not-to-say
    blood_group: Optional[str] = None
    allergies: list[str] = Field(default_factory=list)
    chronic_conditions: list[str] = Field(default_factory=list)
    emergency_contact: Optional[str] = None
    patient_slug: Optional[str] = None
    authorized_hospitals: list[str] = Field(default_factory=list)
    authorized_clinicians: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = {"populate_by_name": True}

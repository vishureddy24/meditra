from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field


class HospitalModel(BaseModel):
    """Stored in the `hospitals` collection."""

    id: str
    name: str
    name_normalized: str
    registration_details: Optional[str] = None
    address: Optional[str] = None
    status: str = "active"  # active | suspended | inactive
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    version: int = 1

    model_config = {"populate_by_name": True}


class HospitalMemberModel(BaseModel):
    """Stored in the `hospital_members` collection."""

    id: str
    hospital_id: str
    user_id: str
    role: str = "staff"  # admin | doctor | staff
    status: str = "pending"  # pending | active | suspended | inactive
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    version: int = 1

    model_config = {"populate_by_name": True}

from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field


class AppointmentModel(BaseModel):
    """Stored in the `appointments` collection."""

    id: str
    patient_id: str
    doctor_id: str
    hospital_id: str
    scheduled_start: datetime
    scheduled_end: datetime
    status: str = "requested"  # requested | confirmed | rejected | cancelled | completed | expired
    reason: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    version: int = 1
    idempotency_key: Optional[str] = None

    model_config = {"populate_by_name": True}

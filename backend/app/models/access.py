from datetime import datetime, timezone
from typing import Optional, List
from pydantic import BaseModel, Field


class PatientDoctorAccessModel(BaseModel):
    """Stored in the `patient_doctor_access` collection."""

    patient_id: str  # patient's Firebase uid
    doctor_id: str   # doctor's Firebase uid
    status: str      # pending | active | rejected | revoked | expired
    access_type: str = "full"  # profile | reports | full
    shared_reports: List[str] = Field(default_factory=list) # List of report file_ids
    requested_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    approved_at: Optional[datetime] = None
    rejected_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = {"populate_by_name": True}


class AuditLogModel(BaseModel):
    """Stored in the `audit_logs` collection."""

    actor_user_id: str
    actor_role: str
    action: str  # VIEW_PATIENT_PROFILE | VIEW_MEDICAL_REPORT | VIEW_LAB_RESULTS | ...
    patient_id: Optional[str] = None
    resource_type: Optional[str] = None
    resource_id: Optional[str] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None

    model_config = {"populate_by_name": True}

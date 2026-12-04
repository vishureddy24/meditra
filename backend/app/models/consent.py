from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class DoctorApplicationModel(BaseModel):
    """Stored in the `doctor_applications` collection."""

    id: str
    user_id: str
    legal_name: str
    registration_number: str
    registration_number_normalized: str
    medical_council: str
    medical_council_normalized: str
    country: str
    country_normalized: str
    qualification: str
    specialty: str
    hospital_or_clinic_name: str
    professional_email: str
    identity_document_storage_key: Optional[str] = None
    license_document_storage_key: Optional[str] = None
    document_status: str = "pending"  # pending | clean | rejected | approved
    malware_scan_status: str = "pending"  # pending | clean | flagged
    status: str = "pending"  # pending | under_review | approved | rejected | withdrawn
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    version: int = 1

    model_config = {"populate_by_name": True}


class ConsentRecordModel(BaseModel):
    """Stored in the `consent_records` collection."""

    id: str
    patient_id: str
    doctor_id: str
    hospital_id: str
    appointment_id: str
    report_ids: List[str]
    permissions: List[str]  # view | download | annotate
    granted_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: datetime
    revoked_at: Optional[datetime] = None
    revoked_by: Optional[str] = None
    revocation_reason: Optional[str] = None
    consent_version: str = "1.0"
    consent_text_hash: str
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    status: str = "active"  # active | revoked | expired
    created_by: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    version: int = 1

    model_config = {"populate_by_name": True}


class ReportAccessGrantModel(BaseModel):
    """Stored in the `report_access_grants` collection."""

    id: str
    patient_id: str
    doctor_id: str
    hospital_id: str
    appointment_id: str
    permission: str  # view | download | annotate
    report_scope: str = "selected"  # selected | date_range | category
    shared_reports: List[str] = Field(default_factory=list)
    starts_at: datetime
    expires_at: datetime
    revoked_at: Optional[datetime] = None
    consent_record_id: str
    status: str = "active"  # active | revoked | expired
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    version: int = 1

    model_config = {"populate_by_name": True}

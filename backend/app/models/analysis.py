from datetime import datetime, timezone
from typing import Optional, List
from pydantic import BaseModel, Field


class AnalysisJobModel(BaseModel):
    """Stored in the `analysis_jobs` collection."""

    id: str
    report_id: str
    patient_id: str
    requested_by: str
    status: str = "pending"  # pending | processing | completed | failed
    input_storage_key: str
    output_storage_key: Optional[str] = None
    n8n_execution_id: Optional[str] = None
    idempotency_key: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    failed_at: Optional[datetime] = None
    retry_count: int = 0
    version: int = 1

    model_config = {"populate_by_name": True}


class N8nServiceCredentialsModel(BaseModel):
    """Stored in the `n8n_service_credentials` collection."""

    id: str
    name: str
    token_hash: str
    scopes: List[str] = Field(default_factory=lambda: ["callback"])
    expires_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = {"populate_by_name": True}

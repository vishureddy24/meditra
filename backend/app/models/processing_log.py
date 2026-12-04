from datetime import datetime, timezone
from pydantic import BaseModel, Field


class ProcessingLogModel(BaseModel):
    report_id: str
    stage: str
    message: str
    severity: str
    extra: dict[str, str] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = {"populate_by_name": True}

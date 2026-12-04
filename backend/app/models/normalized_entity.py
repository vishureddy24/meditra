from datetime import datetime, timezone
from pydantic import BaseModel, Field


class NormalizedEntityModel(BaseModel):
    report_id: str
    entity_type: str
    original_text: str
    normalized_text: str
    source: str
    external_id: str | None = None
    metadata: dict[str, str] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = {"populate_by_name": True}

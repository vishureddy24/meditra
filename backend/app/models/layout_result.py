from datetime import datetime, timezone
from pydantic import BaseModel, Field


class LayoutResultModel(BaseModel):
    report_id: str
    page_number: int
    region_type: str
    bbox: list[float]
    confidence: float
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = {"populate_by_name": True}

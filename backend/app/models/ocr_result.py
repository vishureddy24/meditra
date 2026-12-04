from datetime import datetime, timezone
from typing import Any
from pydantic import BaseModel, Field


class OCRResultModel(BaseModel):
    report_id: str
    page_number: int
    region_type: str
    bounding_box: list[float]
    confidence: float
    text: str
    cleaned_text: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = {"populate_by_name": True}

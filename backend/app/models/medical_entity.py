from datetime import datetime, timezone
from typing import Literal, Any
from pydantic import BaseModel, Field


class MedicalEntityModel(BaseModel):
    report_id: str
    entity_type: Literal["disease", "medicine", "symptom", "procedure", "body_part", "lab_test"]
    text: str
    normalized_text: str | None = None
    start: int | None = None
    end: int | None = None
    confidence: float | None = None
    meta: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = {"populate_by_name": True}

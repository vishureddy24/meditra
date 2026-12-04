from datetime import datetime, timezone
from pydantic import BaseModel, Field


class DrugInformationModel(BaseModel):
    report_id: str
    drug_name: str
    rxcui: str | None = None
    label: dict | None = None
    warnings: list[str] = Field(default_factory=list)
    side_effects: list[str] = Field(default_factory=list)
    contraindications: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = {"populate_by_name": True}

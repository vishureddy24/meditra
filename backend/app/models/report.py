from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field
import uuid


class ReportModel(BaseModel):
    """Stored in the `reports` collection."""

    file_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    uid: str
    original_filename: str = "report.pdf"
    stored_filename: str = ""
    file_path: str = ""
    mime_type: str = "application/pdf"
    file_size: int = 0                        # bytes
    page_count: int = 0
    status: str = "uploaded"             # uploaded | processing | processed | failed
    stage: str = "uploaded"              # uploaded | validating | processing | completed | failed
    progress: int = 0                    # 0 to 100
    processing_history: list[dict] = Field(default_factory=list)
    raw_text: Optional[str] = None
    clean_text: Optional[str] = None
    tables: list[dict] = Field(default_factory=list)
    layout_results: list[dict] = Field(default_factory=list)
    ocr_confidence: Optional[float] = None
    processing_time: Optional[float] = None
    error: Optional[str] = None
    error_details: Optional[dict] = None
    analysis_result: Optional[dict] = None
    disease_entities: list[dict] = Field(default_factory=list)
    standardized_entities: list[dict] = Field(default_factory=list)
    processing_started_at: datetime | None = None
    processing_completed_at: datetime | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = {"populate_by_name": True, "extra": "ignore"}

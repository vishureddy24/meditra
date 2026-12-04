from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel


class ReportResponse(BaseModel):
    file_id: str
    uid: str
    original_filename: str = "report.pdf"
    mime_type: str = "application/pdf"
    file_size: int = 0
    status: str = "uploaded"
    medication_count: int = 0
    condition_count: int = 0
    health_score: Optional[int] = None
    created_at: datetime
    updated_at: datetime


class ReportListResponse(BaseModel):
    reports: list[ReportResponse]
    total: int


class UploadReportResponse(BaseModel):
    success: bool
    status: str
    report_id: str
    message: str


class ErrorWorkflowInfo(BaseModel):
    name: str
    id: Optional[str] = None


class ErrorNodeInfo(BaseModel):
    name: str
    type: Optional[str] = None


class ProcessingErrorDetail(BaseModel):
    code: str
    message: str
    workflow: Optional[ErrorWorkflowInfo] = None
    node: Optional[ErrorNodeInfo] = None
    stage: str
    details: Optional[str] = None
    retryable: bool = False
    timestamp: Optional[str] = None


class StandardizedErrorResponse(BaseModel):
    success: bool = False
    status: str = "failed"
    report_id: str
    job_id: Optional[str] = None
    error: ProcessingErrorDetail


class ReportStatusResponse(BaseModel):
    file_id: str
    status: str
    stage: str
    progress: int
    processing_time: Optional[float] = None
    health_score: Optional[int] = None
    completed_at: Optional[datetime] = None
    error: Optional[str] = None
    error_details: Optional[dict] = None
    updated_at: datetime


class LayoutRegionResponse(BaseModel):
    page: int
    label: str
    bbox: list[float]
    confidence: float


class OCRRegionResponse(BaseModel):
    page: int
    region: str
    text: str
    confidence: float


class TableItem(BaseModel):
    test: str
    value: str
    unit: Optional[str] = None
    flag: Optional[str] = None


class OCRResultResponse(BaseModel):
    file_id: str
    raw_text: str
    clean_text: str
    ocr_confidence: Optional[float] = None


class TableListResponse(BaseModel):
    file_id: str
    tables: List[TableItem]


class MedicalEntityResponse(BaseModel):
    report_id: str
    entity_type: str
    text: str
    normalized_text: Optional[str] = None
    start: Optional[int] = None
    end: Optional[int] = None
    confidence: Optional[float] = None
    created_at: datetime


class NormalizedEntityResponse(BaseModel):
    report_id: str
    entity_type: str
    original_text: str
    normalized_text: str
    source: str
    external_id: Optional[str] = None
    metadata: dict[str, str] = {}
    created_at: datetime


class DrugInformationResponse(BaseModel):
    report_id: str
    drug_name: str
    rxcui: Optional[str] = None
    label: Optional[dict] = None
    warnings: List[str] = []
    side_effects: List[str] = []
    contraindications: List[str] = []
    created_at: datetime


class ProcessReportResponse(BaseModel):
    file_id: str
    status: str
    message: str


class ReportDetailsResponse(BaseModel):
    file_id: str
    uid: str
    original_filename: str = "report.pdf"
    mime_type: str = "application/pdf"
    file_size: int = 0
    page_count: int = 0
    status: str = "uploaded"
    stage: str = "completed"
    progress: int = 100
    ocr_confidence: Optional[float] = None
    processing_time: Optional[float] = None
    raw_text: Optional[str] = None
    clean_text: Optional[str] = None
    disease_entities: Optional[list] = None
    analysis_result: Optional[dict] = None
    processing_history: list[dict] = []
    layout_results: list[dict] = []
    tables: list[dict] = []
    error: Optional[str] = None
    error_details: Optional[dict] = None
    created_at: datetime
    updated_at: datetime


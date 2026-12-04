"""
FastAPI ML Routes for Workflow 2: Medical Entity Extraction.

Endpoints:
  POST /api/ml/extract-diseases   - Disease NER extraction over input text
  GET  /health                    - Machine Learning model health check
  GET  /api/v1/reports/{report_id}/entities - Retrieve stored disease entities for a report
"""

from typing import Any, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Request
from pydantic import BaseModel, Field, model_validator

from app.api.auth.middleware import get_current_user
from app.database import medical_entities_collection, reports_collection
from app.services.disease_ner_service import extract_diseases, get_model_info
from app.services.report_service import get_report_by_id

router = APIRouter(tags=["ML & Entity Extraction"])


class DiseaseExtractionRequest(BaseModel):
    text: Optional[str] = Field(None, description="Raw or cleaned clinical report text")
    cleaned_ocr: Optional[str] = Field(None, description="Alternative field for cleaned OCR text")

    @model_validator(mode="before")
    @classmethod
    def resolve_text_field(cls, data: Any):
        if isinstance(data, dict):
            resolved = data.get("text") or data.get("cleaned_ocr") or ""
            data["text"] = str(resolved)
        return data


class DiseaseEntity(BaseModel):
    entity: str
    normalized_entity: Optional[str] = None
    type: str = "DISEASE"
    assertion: str = "PRESENT"
    confidence: float
    start: int
    end: int


class DiseaseExtractionResponse(BaseModel):
    text: str
    entities: List[DiseaseEntity]


@router.post(
    "/api/ml/extract-diseases",
    response_model=DiseaseExtractionResponse,
    summary="Extract disease entities using Bio_ClinicalBERT model",
)
async def extract_diseases_endpoint(body: DiseaseExtractionRequest):
    """
    Runs Disease Named Entity Recognition using the trained Bio_ClinicalBERT model.
    Processes arbitrary text lengths using contextualized sliding window chunking.
    """
    if not body.text:
        return DiseaseExtractionResponse(text="", entities=[])

    result = extract_diseases(body.text)
    return DiseaseExtractionResponse(**result)


@router.get(
    "/api/ml/health",
    summary="Machine Learning Model & Service Health Check",
)
async def health_check():
    """
    Returns disease NER model status, model name, task, and hardware device.
    """
    return get_model_info()


@router.get(
    "/api/v1/reports/{report_id}/entities",
    summary="Get extracted disease entities for a report",
)
async def get_report_disease_entities(
    report_id: str,
    request: Request,
    user: dict = Depends(get_current_user)
):
    """
    Returns stored Workflow 2 disease entities for a specific report from MongoDB.
    Checks authorization: accessible by patient owner or authorized doctor.
    """
    report = await get_report_by_id(report_id)
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found."
        )

    # Patient owner check
    if report.uid != user["uid"]:
        # Verify doctor access if user is doctor
        if user.get("role") == "doctor":
            from app.api.auth.middleware import require_clinical_report_access
            await require_clinical_report_access(
                patient_id=report.uid,
                report_id=report_id,
                request=request,
                user=user
            )
        elif user.get("role") != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to view entities for this report."
            )

    # Query medical_entities collection
    entity_doc = await medical_entities_collection().find_one({"report_id": report_id})
    if not entity_doc:
        # Fallback to report document if entities stored on report record
        rep_doc = await reports_collection().find_one({"file_id": report_id})
        entities = rep_doc.get("disease_entities", []) if rep_doc else []
        return {
            "patient_id": report.uid,
            "report_id": report_id,
            "workflow": "medical_entity_extraction",
            "model": "emilyalsentzer/Bio_ClinicalBERT",
            "task": "disease_ner",
            "entities": entities
        }

    return {
        "patient_id": entity_doc.get("patient_id", report.uid),
        "report_id": report_id,
        "workflow": entity_doc.get("workflow", "medical_entity_extraction"),
        "model": entity_doc.get("model", "emilyalsentzer/Bio_ClinicalBERT"),
        "task": entity_doc.get("task", "disease_ner"),
        "entities": entity_doc.get("entities", [])
    }

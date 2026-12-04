"""
Pydantic schemas for Workflow 3: Medical Standardization Agent.
"""

from typing import List, Optional, Any
from pydantic import BaseModel, Field, model_validator


class EntityInputItem(BaseModel):
    text: str = Field("", description="Raw or extracted medical entity text")
    confidence: float = Field(1.0, description="NER extraction confidence score (0.0 to 1.0)")
    entity_type: str = Field("DISEASE", description="Entity category: DISEASE, MEDICINE, or LAB_TEST")
    assertion: str = Field("PRESENT", description="Clinical assertion: PRESENT, NEGATED, POSSIBLE, HISTORICAL, or FAMILY_HISTORY")
    normalized_entity: Optional[str] = Field(None, description="Cleaned or normalized clinical entity text")

    @model_validator(mode="before")
    @classmethod
    def resolve_fields(cls, data: Any):
        if isinstance(data, dict):
            resolved_text = data.get("text") or data.get("entity") or ""
            data["text"] = str(resolved_text)
            if "type" in data and ("entity_type" not in data or not data["entity_type"]):
                data["entity_type"] = str(data["type"])
            if "normalized_text" in data and ("normalized_entity" not in data or not data["normalized_entity"]):
                data["normalized_entity"] = data["normalized_text"]
        return data


class BatchStandardizationRequest(BaseModel):
    patient_id: str = Field("UNKNOWN", description="Patient identifier")
    patient_name: Optional[str] = Field("Unknown Patient", description="Patient name")
    report_id: str = Field("UNKNOWN", description="Medical report identifier")
    entities: List[EntityInputItem] = Field(default_factory=list, description="List of extracted medical entities to standardize")


class SingleEntityStandardizationRequest(BaseModel):
    entity_type: str = Field("DISEASE", description="Entity category: DISEASE, MEDICINE, or LAB_TEST")
    text: str = Field(..., description="Raw or extracted medical entity text")


class TerminologyResult(BaseModel):
    system: str = Field(..., description="Terminology standard: ICD-11, RxNorm, or LOINC")
    code: Optional[str] = Field(None, description="Standardized code or ID")
    display: Optional[str] = Field(None, description="Official term display name")
    uri: Optional[str] = Field(None, description="Official concept URI if applicable")
    source_text: str = Field(..., description="Original input text")
    match_status: str = Field(..., description="matched, ambiguous, not_found, or error")
    candidates: Optional[List[dict]] = Field(default=None, description="Candidate details for ambiguous or multi-match queries")
    error_message: Optional[str] = Field(default=None, description="Error message if match_status is error")


class StandardizedEntityResult(BaseModel):
    entity_type: str = Field(..., description="Original entity category")
    source_text: str = Field(..., description="Original extracted text")
    normalized_text: Optional[str] = Field(None, description="Normalized entity text")
    assertion: str = Field("PRESENT", description="Clinical assertion: PRESENT, NEGATED, etc.")
    source_confidence: float = Field(1.0, description="Extraction confidence score")
    standardization: TerminologyResult = Field(..., description="Terminology standardization details")


class BatchStandardizationResponse(BaseModel):
    patient_id: str
    patient_name: Optional[str] = None
    report_id: str
    results: List[StandardizedEntityResult] = Field(default_factory=list)

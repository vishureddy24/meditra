"""
FastAPI Routes for Workflow 3: Medical Standardization Agent.

Endpoints:
  POST /api/v1/standardization        - Batch standardization for entities list
  POST /api/v1/standardization/entity - Single entity terminology lookup
"""

import logging
from typing import Dict, Any
from fastapi import APIRouter, HTTPException, status, BackgroundTasks
from pydantic import ValidationError

from app.schemas.standardization import (
    BatchStandardizationRequest,
    BatchStandardizationResponse,
    SingleEntityStandardizationRequest,
    StandardizedEntityResult,
)
from app.services.standardization_service import (
    standardize_single_entity,
    standardize_batch_entities,
    save_standardized_entities_to_db,
)

router = APIRouter(tags=["Medical Terminology Standardization"])
logger = logging.getLogger(__name__)


@router.post(
    "/api/v1/standardization",
    response_model=BatchStandardizationResponse,
    summary="Standardize a list of extracted medical entities into official terminology standards (ICD-11, RxNorm, LOINC)",
)
async def standardize_batch_endpoint(
    body: BatchStandardizationRequest,
    background_tasks: BackgroundTasks
):
    """
    Converts extracted medical entities into official terminology codes using WHO ICD-11,
    NLM RxNorm, and LOINC Search APIs.
    Does NOT use generative LLMs to guess codes.
    """
    if not body.patient_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="patient_id is required."
        )

    try:
        raw_entities = [item.model_dump() for item in body.entities]
        result = standardize_batch_entities(
            patient_id=body.patient_id,
            patient_name=body.patient_name,
            report_id=body.report_id,
            entities=raw_entities
        )

        # Persist standardized items to MongoDB in background
        if body.report_id and body.report_id != "UNKNOWN":
            background_tasks.add_task(
                save_standardized_entities_to_db,
                patient_id=body.patient_id,
                patient_name=body.patient_name,
                report_id=body.report_id,
                standardized_results=result["results"]
            )

        return BatchStandardizationResponse(**result)

    except ValidationError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_err)
        )
    except Exception as exc:
        logger.exception("[Standardization API Error] Unexpected failure during batch processing.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Medical standardization failed: {str(exc)}"
        )


@router.post(
    "/api/v1/standardization/entity",
    response_model=StandardizedEntityResult,
    summary="Standardize a single medical entity",
)
async def standardize_single_endpoint(body: SingleEntityStandardizationRequest):
    """
    Standardizes a single clinical entity string (e.g. DISEASE -> ICD-11, MEDICINE -> RxNorm, LAB_TEST -> LOINC).
    Useful for testing individual terminology services.
    """
    if not body.text or not body.text.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Entity text cannot be empty."
        )

    try:
        res = standardize_single_entity(
            entity_type=body.entity_type,
            text=body.text
        )
        return StandardizedEntityResult(**res)

    except Exception as exc:
        logger.exception("[Standardization Single Entity Error] Unexpected failure.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Single entity standardization failed: {str(exc)}"
        )

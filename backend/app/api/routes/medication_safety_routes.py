"""
FastAPI Routes for Medication Safety Engine.
Provides endpoints for:
  1. Drug-Drug Interactions (DDI)
  2. Drug-Food Interactions (DFI)
  3. Drug-Disease Clinical Associations (CTD)
  4. Comprehensive Multi-Medication Patient Safety Screening
"""

import logging
from datetime import datetime
from fastapi import APIRouter, HTTPException, status

from app.services.medication_safety.schemas import (
    DDICheckRequest,
    DDIResult,
    DFICheckRequest,
    DFIResult,
    DrugDiseaseCheckRequest,
    DrugDiseaseResult,
    ComprehensiveSafetyCheckRequest,
    ComprehensiveSafetyResult,
)
from app.services.medication_safety.safety_engine import get_safety_engine
from app.services.medication_reconciliation_service import reconcile_patient_medications
from app.services.medication_safety.persistence import (
    persist_and_sync_analysis,
    get_latest_persisted_analysis,
    get_persisted_analysis_by_id,
)
from app.database import medication_reconciliation_history_collection
from app.api.auth.middleware import get_current_user
from fastapi import Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any

_bearer = HTTPBearer(auto_error=False)

async def resolve_analysis_caller(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer)
) -> dict:
    try:
        user = await get_current_user(request, credentials)
        return user
    except HTTPException:
        client_ip = request.client.host if request.client else "127.0.0.1"
        if client_ip in ("127.0.0.1", "localhost", "::1", "testclient"):
            return {
                "uid": request.headers.get("X-Owner-User-Id", ""),
                "role": "internal_pipeline",
                "is_pipeline": True
            }
        raise

class ReconcileRequest(BaseModel):
    patient_id: Optional[str] = Field(None, description="Target patient ID (defaults to authenticated user)")
    synthetic_exposures: Optional[List[Dict[str, Any]]] = Field(None, description="Optional synthetic exposures for testing")

class RunPatientAnalysisRequest(BaseModel):
    patient_id: Optional[str] = Field(None, description="Target patient ID (defaults to authenticated user)")
    owner_user_id: Optional[str] = Field(None, description="Authoritative tenant owner UID")
    report_id: Optional[str] = Field(None, description="Source medical report ID")
    evaluation_context: Optional[str] = Field("AUTHENTICATED_PATIENT", description="Context of evaluation (AUTHENTICATED_PATIENT required for production persistence)")
    food_exposures: Optional[List[str]] = Field(None, description="List of dietary/food exposures")
    simulation_medications: Optional[List[str]] = Field(None, description="Prospective medications to simulate")
    synthetic_exposures: Optional[List[Dict[str, Any]]] = Field(None, description="Synthetic exposures for testing")
    confirmed_diseases: Optional[List[Dict[str, Any]]] = Field(None, description="Confirmed present diseases")
    reconciliation_id: Optional[str] = Field(None, description="Specific reconciliation snapshot ID to evaluate")
    idempotency_key: Optional[str] = Field(None, description="Optional caller-supplied idempotency key")
    auto_persist: Optional[bool] = Field(True, description="Whether to persist and sync results to MongoDB and Neo4j")

router = APIRouter(prefix="/medication-safety", tags=["Medication Safety & Interaction Intelligence"])
logger = logging.getLogger(__name__)


@router.post(
    "/ddi",
    response_model=DDIResult,
    summary="Evaluate Drug-Drug Interaction (DDI)",
    description=(
        "Checks for documented pharmacological interactions between two medications using "
        "canonical DrugBank 6.0 evidence and a TF-IDF + Logistic Regression mechanism classifier. "
        "Identifies self-comparison duplicates and provides explicit uncertainty notes when evidence is absent."
    )
)
async def check_ddi_endpoint(body: DDICheckRequest) -> DDIResult:
    try:
        engine = get_safety_engine()
        result = engine.check_ddi(drug_a=body.drug_a, drug_b=body.drug_b)
        return result
    except Exception as exc:
        logger.exception(f"Error in DDI endpoint: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Medication safety DDI check failed: {str(exc)}"
        )


@router.post(
    "/dfi",
    response_model=DFIResult,
    summary="Evaluate Drug-Food Interaction (DFI)",
    description=(
        "Retrieves dietary precautions, beverage warnings (e.g., grapefruit, alcohol, caffeine, dairy), "
        "and meal timing guidance for a medication from the DrugBank Food Interactions corpus."
    )
)
async def check_dfi_endpoint(body: DFICheckRequest) -> DFIResult:
    try:
        engine = get_safety_engine()
        result = engine.check_dfi(drug=body.drug, food=body.food)
        return result
    except Exception as exc:
        logger.exception(f"Error in DFI endpoint: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Medication safety DFI check failed: {str(exc)}"
        )


@router.post(
    "/drug-disease",
    response_model=DrugDiseaseResult,
    summary="Evaluate Drug-Disease Clinical Association (CTD)",
    description=(
        "Retrieves curated biomedical literature evidence from the Comparative Toxicogenomics Database (CTD). "
        "Distinguishes between therapeutic indications, mechanistic/biomarker associations, and computational gene inferences."
    )
)
async def check_drug_disease_endpoint(body: DrugDiseaseCheckRequest) -> DrugDiseaseResult:
    try:
        engine = get_safety_engine()
        result = engine.check_drug_disease(drug=body.drug, disease=body.disease)
        return result
    except Exception as exc:
        logger.exception(f"Error in Drug-Disease endpoint: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Medication safety Drug-Disease check failed: {str(exc)}"
        )


@router.post(
    "/check",
    response_model=ComprehensiveSafetyResult,
    summary="Comprehensive Multi-Entity Medication Safety Check",
    description=(
        "Conducts multi-medication safety profiling for a patient regimen: all pairwise DDIs, "
        "all relevant food precautions, and all disease-condition safety evidence, with full clinical disclaimers."
    )
)
async def check_comprehensive_safety_endpoint(body: ComprehensiveSafetyCheckRequest) -> ComprehensiveSafetyResult:
    try:
        engine = get_safety_engine()
        result = engine.check_comprehensive_safety(
            medicines=body.medicines,
            conditions=body.conditions,
            foods=body.foods
        )
        return result
    except Exception as exc:
        logger.exception(f"Error in Comprehensive Safety endpoint: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Comprehensive medication safety check failed: {str(exc)}"
        )


@router.post(
    "/reconcile",
    summary="Reconcile Patient Longitudinal Medications",
    description="Reconciles medication exposures across reports into 6 temporal statuses and updates MongoDB and Neo4j."
)
async def reconcile_medications_endpoint(
    body: ReconcileRequest,
    user: dict = Depends(get_current_user)
):
    owner_user_id = user["uid"]
    patient_id = body.patient_id or owner_user_id
    try:
        res = await reconcile_patient_medications(
            owner_user_id=owner_user_id,
            patient_id=patient_id,
            synthetic_exposures=body.synthetic_exposures
        )
        # Convert non-serializable datetimes
        res_serializable = dict(res)
        if isinstance(res_serializable.get("reconciled_at"), datetime):
            res_serializable["reconciled_at"] = res_serializable["reconciled_at"].isoformat()
        return res_serializable
    except Exception as exc:
        logger.exception(f"Error in medication reconciliation endpoint: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Medication reconciliation failed: {str(exc)}"
        )


@router.get(
    "/reconciled",
    summary="Get Reconciled Patient Medication History",
    description="Retrieves the authoritative reconciled medication history for the authenticated patient."
)
async def get_reconciled_medications_endpoint(
    patient_id: Optional[str] = None,
    user: dict = Depends(get_current_user)
):
    owner_user_id = user["uid"]
    target_pid = patient_id or owner_user_id
    try:
        coll = medication_reconciliation_history_collection()
        doc = await coll.find_one({"owner_user_id": owner_user_id, "patient_id": target_pid})
        if not doc:
            return {
                "owner_user_id": owner_user_id,
                "patient_id": target_pid,
                "reconciled_at": None,
                "current_medications": [],
                "historical_medications": [],
                "discontinued_medications": [],
                "proposed_medications": [],
                "uncertain_medications": [],
                "total_exposures_evaluated": 0,
                "total_unique_concepts": 0
            }
        doc["_id"] = str(doc["_id"])
        if isinstance(doc.get("reconciled_at"), datetime):
            doc["reconciled_at"] = doc["reconciled_at"].isoformat()
        return doc
    except Exception as exc:
        logger.exception(f"Error retrieving reconciled medications: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed retrieving reconciled medications: {str(exc)}"
        )


@router.post(
    "/analysis",
    summary="Run & Persist Patient Clinical Interaction Analysis",
    description="Evaluates DDI, DFI, and drug-disease contraindications for the authenticated patient, then persists to MongoDB and synchronizes to Neo4j."
)
async def run_patient_analysis_endpoint(
    request: Request,
    body: RunPatientAnalysisRequest,
    caller: dict = Depends(resolve_analysis_caller)
):
    is_pipeline = caller.get("is_pipeline", False)
    if is_pipeline:
        effective_owner = (body.owner_user_id or caller.get("uid") or "").strip()
        disallowed = {"n8n_pipeline_agent", "mock_owner", "test_owner", "unknown", "none", "null", ""}
        if not effective_owner or effective_owner.lower() in disallowed:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid owner_user_id '{effective_owner}': placeholder and agent identities are strictly forbidden."
            )

        # Cross-tenant verification against report document if report_id provided
        if body.report_id:
            try:
                from app.database import reports_collection
                rep = await reports_collection().find_one({"file_id": body.report_id})
                if rep and rep.get("uid") and rep["uid"] != effective_owner:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail=f"Forbidden: report {body.report_id} is owned by '{rep['uid']}', not '{effective_owner}'."
                    )
            except HTTPException:
                raise
            except Exception as e:
                logger.warning(f"Could not verify report ownership against MongoDB: {e}")

        owner_user_id = effective_owner
        target_pid = body.patient_id or owner_user_id
    else:
        owner_user_id = caller["uid"]
        role = caller.get("role", "patient")
        target_pid = body.patient_id or owner_user_id
        if role == "patient" and target_pid != owner_user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden: Patients may not access or analyze another patient's medication profile."
            )

    eval_context = (body.evaluation_context or "AUTHENTICATED_PATIENT").strip().upper()

    try:
        # If no diseases explicitly passed, retrieve confirmed PRESENT diseases from patient context / graph
        diseases = body.confirmed_diseases
        if diseases is None:
            try:
                from app.services.patient_context_service import get_patient_clinical_context
                ctx = await get_patient_clinical_context(patient_id=target_pid, owner_user_id=owner_user_id)
                diseases = [{"name": d, "assertion": "PRESENT"} for d in ctx.get("confirmed_conditions", [])]
            except Exception as e:
                logger.warning(f"Could not load patient context conditions ({e}); using empty condition list.")
                diseases = []

        engine = get_safety_engine()
        analysis_res = await engine.run_patient_clinical_interaction_analysis(
            owner_user_id=owner_user_id,
            patient_id=target_pid,
            synthetic_exposures=body.synthetic_exposures,
            food_exposures=body.food_exposures,
            confirmed_diseases=diseases,
            simulation_medications=body.simulation_medications,
            reconciliation_id=body.reconciliation_id,
            idempotency_key=body.idempotency_key,
            evaluation_context=eval_context
        )

        sync_result = None
        if body.auto_persist and eval_context == "AUTHENTICATED_PATIENT":
            sync_result = await persist_and_sync_analysis(
                analysis_result=analysis_res,
                owner_user_id=owner_user_id,
                patient_id=target_pid
            )
        else:
            sync_result = {
                "status": "skipped",
                "reason": "synthetic_or_disabled",
                "evaluation_context": eval_context
            }

        res_dict = analysis_res.model_dump()
        res_dict["sync_status"] = sync_result
        return res_dict
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception(f"Error running patient clinical interaction analysis: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Patient clinical interaction analysis failed: {str(exc)}"
        )


@router.get(
    "/analysis/latest",
    summary="Get Latest Persisted Patient Interaction Analysis",
    description="Retrieves the most recent persisted interaction analysis for the authenticated patient."
)
async def get_latest_patient_analysis_endpoint(
    patient_id: Optional[str] = None,
    user: dict = Depends(get_current_user)
):
    owner_user_id = user["uid"]
    role = user.get("role", "patient")
    target_pid = patient_id or owner_user_id

    # Cross-tenant isolation check: Patients can only retrieve their own analysis
    if role == "patient" and target_pid != owner_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: Patients may not access another patient's interaction analysis."
        )
    try:
        doc = await get_latest_persisted_analysis(owner_user_id=owner_user_id, patient_id=target_pid)
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No persisted interaction analysis found for patient {target_pid}."
            )
        return doc
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception(f"Error retrieving latest interaction analysis: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed retrieving latest interaction analysis: {str(exc)}"
        )


@router.get(
    "/analysis/{analysis_id}",
    summary="Get Persisted Patient Interaction Analysis by ID",
    description="Retrieves a specific historical interaction analysis by its unique analysis_id."
)
async def get_patient_analysis_by_id_endpoint(
    analysis_id: str,
    user: dict = Depends(get_current_user)
):
    owner_user_id = user["uid"]
    try:
        doc = await get_persisted_analysis_by_id(analysis_id=analysis_id, owner_user_id=owner_user_id)
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Analysis '{analysis_id}' not found or access unauthorized."
            )
        return doc
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception(f"Error retrieving interaction analysis by ID: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed retrieving interaction analysis by ID: {str(exc)}"
        )



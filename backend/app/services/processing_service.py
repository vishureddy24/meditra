import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import httpx
from bson import ObjectId

from app.config import get_settings
from app.database import get_database, reports_collection, get_client
from app.services.report_service import get_report_by_id, update_report_status
from app.services.medical_analysis_service import analyze_report

logger = logging.getLogger(__name__)


def _is_local_webhook(url: str) -> bool:
    u = (url or "").strip().lower()
    return u.startswith(("http://localhost", "https://localhost", "http://127.0.0.1", "https://127.0.0.1", "http://0.0.0.0"))


async def _run_cloud_fallback(report_id: str, report: Any) -> bool:
    """Runs Gemini Vision + PyMuPDF cloud processing fallback and records failure if it raises."""
    try:
        from app.services.cloud_report_processor import process_report_with_cloud_fallback
        await process_report_with_cloud_fallback(report)
        return True
    except Exception as exc:
        logger.exception("Cloud report processing failed for %s", report_id)
        err_obj = {
            "code": "CLOUD_PROCESSING_FAILED",
            "message": str(exc),
            "stage": "ocr",
            "details": str(exc),
            "retryable": True,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        await update_report_status(
            report_id,
            status_value="failed",
            stage_value="ocr",
            progress_value=100,
            extra={"error": str(exc), "error_details": err_obj, "stage": "ocr"},
        )
        return False


async def schedule_report_processing(report_id: str, auth_header: Optional[str] = None):
    logger.info(f"Starting background processing for report_id: {report_id}")
    report = await get_report_by_id(report_id)
    if not report:
        logger.error(f"Report not found for report_id: {report_id}")
        return

    # Initialize status to validating (progress 15)
    await update_report_status(
        report_id, 
        status_value="processing", 
        stage_value="validating", 
        progress_value=15
    )

    settings = get_settings()
    url = settings.n8n_webhook_url

    if _is_local_webhook(url) and not settings.is_development:
        logger.info("Production environment with local-only n8n webhook (%s); running cloud report processor for %s", url, report_id)
        await _run_cloud_fallback(report_id, report)
        return

    logger.info(f"Triggering n8n workflow at {url}")

    try:
        # Prepare file content and headers
        headers: Dict[str, str] = {}
        if auth_header:
            headers["Authorization"] = auth_header

        with open(report.file_path, "rb") as f:
            files = {
                "data": (report.original_filename, f, report.mime_type)
            }
            data = {
                "patient_id": report.uid,
                "report_id": report.file_id
            }

            # Call n8n webhook with a generous timeout of 180s forwarding Auth header
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    url,
                    files=files,
                    data=data,
                    headers=headers,
                    timeout=180.0
                )

        if response.status_code != 200:
            error_data = {}
            try:
                error_data = response.json()
            except Exception:
                pass
            
            error_obj = error_data.get("error")
            if isinstance(error_obj, dict):
                error_message = error_obj.get("message") or "Processing pipeline failed"
                stage_failed = error_obj.get("stage") or "pipeline"
            else:
                error_message = error_data.get("message") or error_data.get("error") or f"Webhook returned status code {response.status_code}"
                stage_failed = error_data.get("stage") or error_data.get("error_stage") or "n8n_webhook"
                error_obj = {
                    "code": "PIPELINE_HTTP_ERROR",
                    "message": str(error_message),
                    "stage": stage_failed,
                    "details": str(error_data),
                    "retryable": True,
                    "timestamp": datetime.now(timezone.utc).isoformat()
                }

            logger.error(f"n8n webhook failed. Stage: {stage_failed}, Error: {error_message}")
            await update_report_status(
                report_id,
                status_value="failed",
                stage_value=stage_failed,
                progress_value=100,
                extra={"error": error_message, "error_details": error_obj, "stage": stage_failed}
            )
            return

        result = response.json()
        logger.info(f"n8n processing complete response: {result}")

        # Check if the pipeline returned an explicit failure payload
        if result.get("success") is False or result.get("status") == "failed":
            error_obj = result.get("error") or {}
            if isinstance(error_obj, dict):
                error_message = error_obj.get("message", "Pipeline execution failed")
                stage_failed = error_obj.get("stage", "pipeline")
            else:
                error_message = str(result.get("message") or error_obj or "Pipeline execution failed")
                stage_failed = result.get("stage", "pipeline")
                error_obj = {
                    "code": "PIPELINE_EXECUTION_FAILED",
                    "message": error_message,
                    "stage": stage_failed,
                    "details": str(result),
                    "retryable": True,
                    "timestamp": datetime.now(timezone.utc).isoformat()
                }

            logger.error(f"Pipeline reported failure for {report_id}: {error_message}")
            await update_report_status(
                report_id,
                status_value="failed",
                stage_value=stage_failed,
                progress_value=100,
                extra={"error": error_message, "error_details": error_obj, "stage": stage_failed}
            )
            return

        # At this stage, Workflow 5 (Final Persistence) has persisted the report to MongoDB.
        # Verify the report document status in MongoDB.
        persisted_doc = await reports_collection().find_one({"file_id": report_id})
        if persisted_doc and persisted_doc.get("status") == "processed":
            logger.info(f"Report {report_id} verified successfully processed in MongoDB by Workflow 5.")
            return

        # Fallback: if Workflow 5 returned payload but direct DB write needs confirmation
        logger.info(f"Finalizing report {report_id} record verification...")
        now = datetime.now(timezone.utc)
        await reports_collection().find_one_and_update(
            {"file_id": report_id},
            {
                "$set": {
                    "status": "processed",
                    "stage": "completed",
                    "progress": 100,
                    "error": None,
                    "error_details": None,
                    "updated_at": now,
                    "processing_completed_at": now
                },
                "$push": {"processing_history": {"stage": "completed", "time": now}}
            }
        )
        logger.info(f"Report {report_id} successfully finalized.")

    except httpx.RequestError as exc:
        logger.warning(f"n8n webhook unreachable ({exc}); checking cloud Gemini fallback for {report_id}")
        if (settings.gemini_api_key or "").strip():
            await _run_cloud_fallback(report_id, report)
            return

        logger.error(f"HTTP request error connection failed to n8n webhook: {exc}")
        conn_error = {
            "code": "N8N_CONNECTION_FAILED",
            "message": f"Failed to connect to n8n OCR workflow engine: {str(exc)}",
            "workflow": {
                "name": "Medical Report Processing Agent",
                "id": "BOytz1yxw3qdsdAv"
            },
            "node": {
                "name": "Medical Report Webhook",
                "type": "n8n-nodes-base.webhook"
            },
            "stage": "n8n_connection",
            "details": "Connection to webhook endpoint timed out or was refused",
            "retryable": True,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        await update_report_status(
            report_id,
            status_value="failed",
            stage_value="n8n_connection",
            progress_value=100,
            extra={"error": conn_error["message"], "error_details": conn_error, "stage": "n8n_connection"}
        )
    except Exception as exc:
        logger.exception(f"Unexpected error during report processing for {report_id}")
        internal_err = {
            "code": "INTERNAL_PROCESSING_ERROR",
            "message": f"An internal error occurred: {str(exc)}",
            "stage": "internal_error",
            "details": str(exc),
            "retryable": False,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        await update_report_status(
            report_id,
            status_value="failed",
            stage_value="internal_error",
            progress_value=100,
            extra={"error": internal_err["message"], "error_details": internal_err, "stage": "internal_error"}
        )


async def get_report_status(report_id: str) -> Optional[dict]:
    """Retrieve real-time report status from database."""
    doc = await reports_collection().find_one({"file_id": report_id})
    if not doc:
        return None

    analysis = doc.get("analysis_result") or {}
    health_score = analysis.get("health_score")

    return {
        "file_id": doc.get("file_id"),
        "uid": doc.get("uid"),
        "status": doc.get("status", "uploaded"),
        "stage": doc.get("stage", "uploaded"),
        "progress": doc.get("progress", 0),
        "processing_time": doc.get("processing_time"),
        "health_score": health_score,
        "completed_at": doc.get("processing_completed_at"),
        "error": doc.get("error"),
        "error_details": doc.get("error_details"),
        "updated_at": doc.get("updated_at"),
    }


async def process_report_pipeline(report_id: str):
    # Backward compatibility stub
    pass

async def get_ocr_result(report_id: str) -> dict:
    # Stub — not used in process routes
    return {"file_id": report_id, "raw_text": "", "clean_text": "", "ocr_confidence": 0.0}

async def get_entities(report_id: str) -> list:
    return []

async def get_normalized_entities(report_id: str) -> list:
    return []

async def get_drug_information(report_id: str) -> list:
    return []

async def get_layout_results(report_id: str) -> list:
    return []

async def get_table_results(report_id: str) -> list:
    return []


async def dispatch_workflow_6_clinical_interaction_screening(
    owner_user_id: str,
    patient_id: str,
    report_id: str,
    reconciliation_id: Optional[str] = None,
    evaluation_context: str = "AUTHENTICATED_PATIENT",
    auth_header: Optional[str] = None,
    timeout_seconds: float = 15.0,
    webhook_url_override: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Dispatches asynchronous or sequenced clinical interaction screening to n8n Workflow 6.
    Propagates authenticated tenant identity, patient external ID, report ID, reconciliation
    snapshot anchor, and evaluation context.
    
    Guarantees graceful fail-safe handling: if n8n is unreachable or times out, logs structured
    warnings/audit logs without raising an uncaught exception that would abort medical report ingestion.
    """
    # 1. Validate mandatory tenant and entity parameters
    clean_owner = str(owner_user_id or "").strip()
    clean_patient = str(patient_id or "").strip()
    clean_report = str(report_id or "").strip()

    disallowed_owners = {"n8n_pipeline_agent", "mock_owner", "test_owner", "unknown", "none", "null", ""}
    if not clean_owner or clean_owner.lower() in disallowed_owners:
        msg = f"Dispatch rejected: invalid or placeholder owner_user_id '{clean_owner}'."
        logger.error(msg)
        return {
            "dispatched": False,
            "status": "invalid_owner",
            "error": msg,
            "owner_user_id": clean_owner,
            "patient_id": clean_patient,
            "report_id": clean_report,
        }

    if not clean_patient or not clean_report:
        msg = f"Dispatch rejected: patient_id ('{clean_patient}') and report_id ('{clean_report}') are required."
        logger.error(msg)
        return {
            "dispatched": False,
            "status": "missing_parameters",
            "error": msg,
            "owner_user_id": clean_owner,
            "patient_id": clean_patient,
            "report_id": clean_report,
        }

    settings = get_settings()
    url = webhook_url_override or getattr(settings, "n8n_workflow_6_webhook_url", "http://localhost:5678/webhook/workflow-6-clinical-interaction-analysis")

    payload = {
        "owner_user_id": clean_owner,
        "patient_id": clean_patient,
        "report_id": clean_report,
        "reconciliation_id": reconciliation_id or f"REC-REPORT-{clean_report}",
        "evaluation_context": evaluation_context,
        "auto_persist": True,
        "dispatched_at": datetime.now(timezone.utc).isoformat(),
    }

    if _is_local_webhook(url) and not settings.is_development:
        return {
            "dispatched": False,
            "status": "skipped_local_in_prod",
            "payload": payload,
        }

    headers: Dict[str, str] = {
        "Content-Type": "application/json",
        "X-Owner-User-Id": clean_owner,
        "X-Patient-Id": clean_patient,
        "X-Report-Id": clean_report,
        "X-Evaluation-Context": evaluation_context,
    }
    if auth_header:
        headers["Authorization"] = auth_header

    logger.info(
        "Dispatching Workflow 6 screening to %s for owner=%s, patient=%s, report=%s, rec=%s",
        url, clean_owner, clean_patient, clean_report, payload["reconciliation_id"]
    )

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                url,
                json=payload,
                headers=headers,
                timeout=timeout_seconds,
            )

        if resp.status_code in (200, 201):
            res_data = {}
            try:
                res_data = resp.json()
            except Exception:
                pass
            logger.info("Workflow 6 screening successfully triggered for report %s", clean_report)
            return {
                "dispatched": True,
                "status": "completed",
                "status_code": resp.status_code,
                "payload": payload,
                "response": res_data,
            }
        else:
            logger.warning(
                "Workflow 6 webhook returned non-200 status (%d): %s. Report persistence remains intact.",
                resp.status_code, resp.text
            )
            return {
                "dispatched": False,
                "status": "webhook_http_error",
                "status_code": resp.status_code,
                "error": resp.text,
                "payload": payload,
            }

    except (httpx.TimeoutException, httpx.ConnectError, httpx.RequestError) as exc:
        logger.warning(
            "Workflow 6 webhook unreachable or timed out (%s). Report persistence remains intact.",
            exc
        )
        return {
            "dispatched": False,
            "status": "n8n_unreachable",
            "error": str(exc),
            "payload": payload,
        }
    except Exception as exc:
        logger.exception("Unexpected error during Workflow 6 screening dispatch for report %s: %s", clean_report, exc)
        return {
            "dispatched": False,
            "status": "unexpected_error",
            "error": str(exc),
            "payload": payload,
        }

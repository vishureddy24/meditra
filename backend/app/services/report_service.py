"""
Handles file validation, storage, and metadata persistence for uploaded reports.
"""

import uuid
import mimetypes
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import HTTPException, UploadFile, status
from pymongo import ReturnDocument

from app.config import get_settings
from app.database import reports_collection
from app.models import ReportModel
from app.schemas import ReportResponse, ReportListResponse


def _get_upload_dir() -> Path:
    settings = get_settings()
    path = Path(settings.upload_directory)
    path.mkdir(parents=True, exist_ok=True)
    return path


async def save_report(uid: str, file: UploadFile) -> ReportResponse:
    from app.services.file_validator import sanitize_filename, validate_file_header, run_antivirus_scan, get_private_storage_path

    # Read the full file contents
    contents = await file.read()
    file_size = len(contents)

    if file_size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    # 10 MB hard upload size limit
    if file_size > 10 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File too large. Maximum allowed size is 10 MB.",
        )

    # Magic-byte file-signature check
    sig_ok, sig_msg = validate_file_header(contents, file.filename or "")
    if not sig_ok:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=sig_msg
        )

    # Antivirus sandbox scan
    scan_ok, scan_msg = run_antivirus_scan(contents)
    if not scan_ok:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=scan_msg
        )

    # Generate random path & sanitize filenames
    file_id = str(uuid.uuid4())
    sanitized_name = sanitize_filename(file.filename or "report.pdf")
    stored_path = get_private_storage_path()
    
    upload_dir = _get_upload_dir()
    # Flatten/encode folder path safely for local storage
    file_path = upload_dir / stored_path.replace("/", "_")

    with open(file_path, "wb") as f:
        f.write(contents)

    # Persist metadata to MongoDB
    now = datetime.now(timezone.utc)
    report = ReportModel(
        file_id=file_id,
        uid=uid,
        original_filename=sanitized_name,
        stored_filename=stored_path,
        file_path=str(file_path),
        mime_type=file.content_type or "application/pdf",
        file_size=file_size,
        status="uploaded",
        created_at=now,
        updated_at=now,
    )

    await reports_collection().insert_one(report.model_dump())

    return ReportResponse(
        file_id=report.file_id,
        uid=report.uid,
        original_filename=report.original_filename,
        mime_type=report.mime_type,
        file_size=report.file_size,
        status=report.status,
        created_at=report.created_at,
        updated_at=report.updated_at,
    )


async def get_report_by_id(report_id: str) -> ReportModel | None:
    doc = await reports_collection().find_one({"file_id": report_id})
    return ReportModel(**doc) if doc else None


async def update_report_status(
    report_id: str, 
    status_value: str, 
    stage_value: str | None = None,
    progress_value: int | None = None,
    extra: dict[str, Any] | None = None
) -> ReportModel | None:
    now = datetime.now(timezone.utc)
    update = {"status": status_value, "updated_at": now}
    
    if stage_value is not None:
        update["stage"] = stage_value
    if progress_value is not None:
        update["progress"] = progress_value
        
    if status_value == "processing":
        update["processing_started_at"] = now
    if status_value in ("completed", "processed"):
        update["processing_completed_at"] = now
        update["stage"] = "completed"
        update["progress"] = 100
        
    if status_value == "failed" and extra and "error" in extra:
        update["error"] = extra.get("error", "Processing failed")
        update["error_details"] = extra.get("error_details")
        update["stage"] = extra.get("stage", "failed")
        update["progress"] = 100
        
    if extra is not None and status_value != "failed":
        update["analysis_result"] = extra

    # Append to processing timeline
    history_entry = {
        "stage": stage_value or status_value,
        "time": now
    }

    doc = await reports_collection().find_one_and_update(
        {"file_id": report_id},
        {
            "$set": update,
            "$push": {"processing_history": history_entry}
        },
        return_document=ReturnDocument.AFTER,
    )
    return ReportModel(**doc) if doc else None


async def list_reports(uid: str, skip: int = 0, limit: int = 20) -> ReportListResponse:
    from app.services.dashboard_service import _compute_report_entity_counts
    from app.services.medication_safety.normalization import get_known_drugs_set, is_test_report_record

    cursor = (
        reports_collection()
        .find({"$or": [{"uid": uid}, {"owner_user_id": uid}]})
        .sort("created_at", -1)
        .skip(skip)
        .limit(limit)
    )
    raw_docs = await cursor.to_list(length=limit)
    docs = [d for d in raw_docs if not is_test_report_record(d)]
    total = len(docs) if skip == 0 and len(raw_docs) < limit else await reports_collection().count_documents({"$or": [{"uid": uid}, {"owner_user_id": uid}]})
    known_drugs = get_known_drugs_set()

    now = datetime.now(timezone.utc)
    reports: list[ReportResponse] = []
    for d in docs:
        file_id = str(d.get("file_id") or d.get("_id") or "")
        original_filename = (
            d.get("original_filename")
            or d.get("filename")
            or f"Medical_Report_{file_id[:8]}.pdf"
        )
        mime_type = d.get("mime_type") or "application/pdf"
        file_size = int(d.get("file_size") or 0)
        status_val = d.get("status") or "processed"
        created_at = d.get("created_at") or now
        updated_at = d.get("updated_at") or created_at
        med_count, cond_count = _compute_report_entity_counts(d, known_drugs)
        analysis = d.get("analysis_result") if isinstance(d.get("analysis_result"), dict) else {}

        reports.append(
            ReportResponse(
                file_id=file_id,
                uid=str(d.get("uid") or uid),
                original_filename=original_filename,
                mime_type=mime_type,
                file_size=file_size,
                status=status_val,
                medication_count=med_count,
                condition_count=cond_count,
                health_score=analysis.get("health_score"),
                created_at=created_at,
                updated_at=updated_at,
            )
        )

    return ReportListResponse(reports=reports, total=total)


async def delete_report_for_user(report_id: str, uid: str) -> bool:
    """
    Deletes a medical report owned by `uid`, along with physical file on disk
    and associated extracted entities.
    Returns True if deleted, False if not found or unauthorized.
    """
    report_doc = await reports_collection().find_one({"file_id": report_id, "uid": uid})
    if not report_doc:
        return False

    # 1. Delete physical file if present
    file_path_str = report_doc.get("file_path")
    if file_path_str:
        try:
            p = Path(file_path_str)
            if p.exists() and p.is_file():
                p.unlink()
        except Exception:
            pass

    # 2. Delete extracted medical entities & standardized entities
    from app.database import medical_entities_collection
    from app.database.collections import standardized_medical_entities_collection

    await medical_entities_collection().delete_many({"report_id": report_id, "patient_id": uid})
    await standardized_medical_entities_collection().delete_many({"report_id": report_id, "patient_id": uid})

    # 3. Delete report document
    res = await reports_collection().delete_one({"file_id": report_id, "uid": uid})
    return res.deleted_count > 0


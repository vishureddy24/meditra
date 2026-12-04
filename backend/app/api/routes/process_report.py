from datetime import datetime
from fastapi import APIRouter, HTTPException, status, BackgroundTasks, Request
from app.api.auth import CurrentUser
from app.schemas import (
    ReportStatusResponse,
    OCRResultResponse,
    LayoutRegionResponse,
    TableListResponse,
)
from app.services import (
    get_report_by_id,
    schedule_report_processing,
    get_report_status,
    get_ocr_result,
    get_layout_results,
    get_table_results,
    update_report_status,
)

router = APIRouter(tags=["processing"])


@router.post(
    "/process-report/{report_id}",
    response_model=ReportStatusResponse,
    summary="Start asynchronous OCR processing for an uploaded report",
)
async def process_report(
    report_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    current_user: CurrentUser,
):
    authorization = request.headers.get("authorization") or request.headers.get("Authorization")
    uid = current_user["uid"]
    report = await get_report_by_id(report_id)
    if not report or report.uid != uid:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    if report.status == "processing":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Report is already processing.")

    background_tasks.add_task(schedule_report_processing, report_id, auth_header=authorization)
    await update_report_status(report_id, "processing")
    return ReportStatusResponse(
        file_id=report_id,
        status="processing",
        page_count=report.page_count,
        processing_time=None,
        error=None,
        updated_at=datetime.utcnow(),
    )


@router.get(
    "/report/{report_id}/status",
    response_model=ReportStatusResponse,
    summary="Get current processing status for a report",
)
async def report_status(report_id: str, current_user: CurrentUser):
    status_doc = await get_report_status(report_id)
    if not status_doc or status_doc["uid"] != current_user["uid"]:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    return ReportStatusResponse(**status_doc)


@router.get(
    "/report/{report_id}/ocr",
    response_model=OCRResultResponse,
    summary="Get raw and cleaned OCR text for a report",
)
async def get_ocr(report_id: str, current_user: CurrentUser):
    report = await get_report_by_id(report_id)
    if not report or report.uid != current_user["uid"]:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    return OCRResultResponse(
        file_id=report.file_id,
        raw_text=report.raw_text or "",
        clean_text=report.clean_text or "",
        ocr_confidence=report.ocr_confidence,
    )


@router.get(
    "/report/{report_id}/layout",
    response_model=list[LayoutRegionResponse],
    summary="Get layout detection results for a report",
)
async def get_layout(report_id: str, current_user: CurrentUser):
    report = await get_report_by_id(report_id)
    if not report or report.uid != current_user["uid"]:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    return [LayoutRegionResponse(**region) for region in report.layout_results]


@router.get(
    "/report/{report_id}/tables",
    response_model=TableListResponse,
    summary="Get extracted tables for a report",
)
async def get_tables(report_id: str, current_user: CurrentUser):
    report = await get_report_by_id(report_id)
    if not report or report.uid != current_user["uid"]:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    return TableListResponse(file_id=report.file_id, tables=report.tables or [])

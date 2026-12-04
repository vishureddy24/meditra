"""
/upload and /reports endpoints.
"""

from fastapi import APIRouter, UploadFile, File, Query, status, BackgroundTasks, Request
from app.api.auth import CurrentUser
from app.schemas import ReportResponse, ReportListResponse, MessageResponse, UploadReportResponse, ReportDetailsResponse
from app.services import save_report, list_reports, schedule_report_processing, update_report_status, get_report_by_id

router = APIRouter(tags=["reports"])


@router.post(
    "/upload",
    response_model=UploadReportResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a medical report",
)
async def upload_report(
    request: Request,
    background_tasks: BackgroundTasks,
    current_user: CurrentUser,
    file: UploadFile = File(..., description="PDF, JPG, or PNG — max 20 MB"),
):
    authorization = request.headers.get("authorization") or request.headers.get("Authorization")
    uid = current_user["uid"]
    report = await save_report(uid, file)
    
    # Automatically schedule processing in background forwarding auth header
    background_tasks.add_task(schedule_report_processing, report.file_id, auth_header=authorization)
    await update_report_status(
        report.file_id, 
        status_value="processing", 
        stage_value="uploaded", 
        progress_value=10
    )
    
    return UploadReportResponse(
        success=True,
        status="processing",
        report_id=report.file_id,
        message="Medical report uploaded successfully. OCR processing has started."
    )


@router.get(
    "/reports",
    response_model=ReportListResponse,
    summary="List uploaded reports for current user",
)
async def get_reports(
    current_user: CurrentUser,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
):
    uid = current_user["uid"]
    return await list_reports(uid, skip=skip, limit=limit)


@router.get(
    "/report/{report_id}",
    response_model=ReportDetailsResponse,
    summary="Get complete report details and analysis",
)
async def get_report_details(
    report_id: str,
    request: Request,
    current_user: CurrentUser
):
    from fastapi import HTTPException
    from app.api.auth.middleware import require_clinical_report_access

    report = await get_report_by_id(report_id)
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found."
        )

    # Patient owner can query their own report
    if report.uid == current_user["uid"]:
        return report

    # Verify if active, verified doctor has unexpired, unrevoked consent to view this report
    await require_clinical_report_access(
        patient_id=report.uid,
        report_id=report_id,
        request=request,
        user=current_user
    )

    return report


@router.delete(
    "/report/{report_id}",
    response_model=MessageResponse,
    summary="Delete a medical report owned by current user",
)
async def delete_report(
    report_id: str,
    current_user: CurrentUser,
):
    from fastapi import HTTPException
    from app.services.report_service import delete_report_for_user

    report = await get_report_by_id(report_id)
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found."
        )

    # Security check: User can ONLY delete reports owned by their account
    if report.uid != current_user["uid"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to delete this report."
        )

    deleted = await delete_report_for_user(report_id, current_user["uid"])
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete report."
        )

    return MessageResponse(message="Medical report successfully deleted.")


@router.post(
    "/report/{report_id}/retry",
    response_model=MessageResponse,
    summary="Retry background pipeline processing for a stuck or failed report",
)
async def retry_report(
    report_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    current_user: CurrentUser,
):
    from fastapi import HTTPException

    report = await get_report_by_id(report_id)
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report not found."
        )

    if report.uid != current_user["uid"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to retry processing for this report."
        )

    authorization = request.headers.get("authorization") or request.headers.get("Authorization")
    await update_report_status(
        report_id,
        status_value="processing",
        stage_value="retrying",
        progress_value=5,
    )
    background_tasks.add_task(schedule_report_processing, report_id, auth_header=authorization)
    return MessageResponse(message="Report processing restarted successfully.")



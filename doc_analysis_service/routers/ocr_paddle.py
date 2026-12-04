from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from typing import List
from services import run_ocr_on_crops

router = APIRouter(tags=["Text OCR"])

class OCRRequest(BaseModel):
    images: List[str] = Field(..., description="List of base64-encoded image crops to run OCR on")

@router.post("/ocr-paddle", summary="Run PaddleOCR on multiple base64-encoded image crops")
async def ocr_paddle(payload: OCRRequest):
    if not payload.images:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="List of images cannot be empty."
        )
        
    try:
        ocr_results = run_ocr_on_crops(payload.images)
        return {
            "status": "success",
            "results": ocr_results
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"OCR execution failed: {str(e)}"
        )

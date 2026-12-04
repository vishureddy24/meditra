from fastapi import APIRouter, UploadFile, File, HTTPException, status
from services import detect_layout_regions

router = APIRouter(tags=["Layout Detection"])

@router.post("/doclaynet-detect", summary="Detect document layout regions using DocLayNet model")
async def doclaynet_detect(
    file: UploadFile = File(..., description="The document page image file")
):
    # Verify file is an image
    if not file.content_type.startswith("image/"):
        # Double check extension just in case content_type isn't set properly
        ext = file.filename.split(".")[-1].lower()
        if ext not in ["jpg", "jpeg", "png", "bmp", "tiff"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded file is not an image."
            )
            
    try:
        image_bytes = await file.read()
        if not image_bytes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded file is empty."
            )
            
        regions = await detect_layout_regions(image_bytes)
        return {
            "status": "success",
            "regions_count": len(regions),
            "regions": regions
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Layout detection failed: {str(e)}"
        )

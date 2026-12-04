import io
import json
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, status
from PIL import Image
from services import crop_image_regions_helper

router = APIRouter(tags=["Region Cropping"])

@router.post("/crop-regions", summary="Crop regions from an image based on bounding boxes")
async def crop_regions(
    image: UploadFile = File(..., description="The source image file"),
    regions: str = Form(..., description="JSON string array of regions: [{'type': '...', 'bbox': [x1, y1, x2, y2]}]")
):
    # 1. Parse regions JSON
    try:
        parsed_regions = json.loads(regions)
    except json.JSONDecodeError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid regions JSON format: {str(e)}"
        )
        
    if not isinstance(parsed_regions, list):
        if isinstance(parsed_regions, dict):
            parsed_regions = [parsed_regions]
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Regions must be a JSON array of objects"
            )

    # 2. Open and validate the image file
    try:
        image_bytes = await image.read()
        pil_image = Image.open(io.BytesIO(image_bytes))
        pil_image.verify()
        pil_image = Image.open(io.BytesIO(image_bytes))  # re-open after verify
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid or corrupted image file: {str(e)}"
        )

    # 3. Call the helper to do the work
    try:
        cropped_sections = crop_image_regions_helper(pil_image, parsed_regions)
        return {
            "status": "success",
            "cropped_sections": cropped_sections
        }
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(val_err)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to crop image sections: {str(e)}"
        )

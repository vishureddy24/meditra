import io
import json
import base64
from typing import List, Dict, Any
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from PIL import Image

app = FastAPI(
    title="Standalone Crop Service Microservice",
    description="A microservice to crop bounding box regions from uploaded document images.",
    version="1.0.0"
)

# CORS middleware configured for n8n (http://localhost:5678)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5678", "http://127.0.0.1:5678", "http://localhost:8000", "http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/crop-regions", summary="Crop multiple bounding box regions from an image")
async def crop_regions(
    image: UploadFile = File(..., description="The source image file (PNG, JPEG, etc.)"),
    regions: str = Form(..., description="JSON string array of regions: [{'type': '...', 'bbox': [x1, y1, x2, y2]}]")
):
    # 1. Parse and validate the regions JSON
    try:
        parsed_regions = json.loads(regions)
    except json.JSONDecodeError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid regions JSON format: {str(e)}"
        )
    
    if not isinstance(parsed_regions, list):
        # Allow a single object by converting to list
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
        # Verify it's a valid image
        pil_image.verify()
        # verify() closes the file, we must re-open it
        pil_image = Image.open(io.BytesIO(image_bytes))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid or corrupted image file: {str(e)}"
        )

    width, height = pil_image.size
    cropped_sections = []

    # 3. Crop each region
    for idx, region in enumerate(parsed_regions):
        if not isinstance(region, dict):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Region at index {idx} must be a JSON object"
            )
            
        region_type = region.get("type", "unknown")
        bbox = region.get("bbox")
        
        if bbox is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Region at index {idx} is missing the 'bbox' key"
            )
            
        if not isinstance(bbox, list) or len(bbox) != 4:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Region at index {idx} bbox must be a list of 4 floats/integers [x1, y1, x2, y2]"
            )

        try:
            x1, y1, x2, y2 = [float(val) for val in bbox]
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Region at index {idx} bbox values must be numbers"
            )

        # Coordinate Validation
        if x1 >= x2 or y1 >= y2:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Region at index {idx} has invalid bbox coordinates. Ensure x1 < x2 and y1 < y2 (got {bbox})"
            )

        # Crop boundaries containment checks (clip to image dimensions to prevent PIL errors but warn if completely out)
        if x1 < 0 or y1 < 0 or x2 > width or y2 > height:
            # We clip coordinates to stay within image boundaries
            x1_clipped = max(0.0, min(x1, float(width)))
            y1_clipped = max(0.0, min(y1, float(height)))
            x2_clipped = max(0.0, min(x2, float(width)))
            y2_clipped = max(0.0, min(y2, float(height)))
            
            if x1_clipped >= x2_clipped or y1_clipped >= y2_clipped:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Region at index {idx} bbox {bbox} is completely out of image dimensions ({width}x{height})"
                )
            x1, y1, x2, y2 = x1_clipped, y1_clipped, x2_clipped, y2_clipped

        # Crop the region
        try:
            cropped_img = pil_image.crop((int(x1), int(y1), int(x2), int(y2)))
            
            # Encode cropped image as base64 PNG
            buffer = io.BytesIO()
            cropped_img.save(buffer, format="PNG")
            img_str = base64.b64encode(buffer.getvalue()).decode("utf-8")
            
            cropped_sections.append({
                "type": region_type,
                "bbox": [x1, y1, x2, y2],
                "image": img_str
            })
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to crop region at index {idx}: {str(e)}"
            )

    return {
        "status": "success",
        "cropped_sections": cropped_sections
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("crop_service:app", host="0.0.0.0", port=8001, reload=True)

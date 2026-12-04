import io
import base64
from typing import List, Dict, Any
from PIL import Image

def crop_image_regions_helper(pil_image: Image.Image, regions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Crops multiple bounding box regions from a PIL Image.
    
    regions: list of dicts with:
        - type: str (e.g. Header, Text, Table)
        - bbox: list of 4 floats/ints [x1, y1, x2, y2]
    
    Returns: list of dicts with:
        - type: str
        - bbox: list of 4 floats (possibly clipped to image bounds)
        - image: base64-encoded PNG string of the cropped region
    """
    width, height = pil_image.size
    cropped_sections = []

    for idx, region in enumerate(regions):
        if not isinstance(region, dict):
            raise ValueError(f"Region at index {idx} must be a dictionary")
            
        region_type = region.get("type", "unknown")
        bbox = region.get("bbox")
        
        if bbox is None:
            raise ValueError(f"Region at index {idx} is missing the 'bbox' key")
            
        if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
            raise ValueError(f"Region at index {idx} bbox must be a list of 4 values [x1, y1, x2, y2]")

        try:
            x1, y1, x2, y2 = [float(val) for val in bbox]
        except ValueError:
            raise ValueError(f"Region at index {idx} bbox values must be numbers")

        # Coordinate Validation
        if x1 >= x2 or y1 >= y2:
            raise ValueError(f"Region at index {idx} has invalid bbox coordinates. Ensure x1 < x2 and y1 < y2 (got {bbox})")

        # Clip coordinates to stay within image boundaries
        x1_clipped = max(0.0, min(x1, float(width)))
        y1_clipped = max(0.0, min(y1, float(height)))
        x2_clipped = max(0.0, min(x2, float(width)))
        y2_clipped = max(0.0, min(y2, float(height)))
        
        if x1_clipped >= x2_clipped or y1_clipped >= y2_clipped:
            raise ValueError(f"Region at index {idx} bbox {bbox} is completely out of image dimensions ({width}x{height})")
            
        x1, y1, x2, y2 = x1_clipped, y1_clipped, x2_clipped, y2_clipped

        # Crop the region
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

    return cropped_sections

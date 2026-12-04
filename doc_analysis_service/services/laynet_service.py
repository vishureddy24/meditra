import io
import httpx
from typing import List, Dict, Any
from PIL import Image
from config import settings

_local_pipeline = None


def get_local_pipeline():
    """
    Lazily loads the local Hugging Face object-detection pipeline
    to avoid slow startup times and resource usage when importing.
    """
    global _local_pipeline
    if _local_pipeline is None:
        try:
            from transformers import pipeline
            import torch
            # Check if CUDA is available
            device = 0 if torch.cuda.is_available() else -1
            print(f"Initializing local object-detection pipeline for model: {settings.DOCLAYNET_MODEL} on device: {device}")
            _local_pipeline = pipeline("object-detection", model=settings.DOCLAYNET_MODEL, device=device)
        except ImportError as imp_err:
            import traceback
            print(traceback.format_exc())
            raise RuntimeError(
                "Local model dependencies (torch, transformers) are not installed. "
                "Please run `pip install torch transformers` or configure a valid `HF_API_KEY` to use the HF Inference API."
            ) from imp_err
        except Exception as e:
            import traceback
            print(traceback.format_exc())
            raise RuntimeError(f"Failed to load local object detection model {settings.DOCLAYNET_MODEL}: {str(e)}")
    return _local_pipeline


async def query_hf_inference_api(image_bytes: bytes) -> List[Dict[str, Any]]:
    """
    Sends the image bytes directly to Hugging Face Inference API.
    Supports both authenticated and anonymous requests.
    """
    headers = {
        "Content-Type": "image/png"
    }
    if settings.HF_API_KEY:
        headers["Authorization"] = f"Bearer {settings.HF_API_KEY}"
        
    async with httpx.AsyncClient() as client:
        response = await client.post(
            settings.HF_INFERENCE_URL_DOCLAYNET,
            headers=headers,
            content=image_bytes,
            timeout=30.0
        )
        if response.status_code == 200:
            return response.json()
        elif response.status_code == 503:
            # Model might be loading on Hugging Face servers
            raise RuntimeError("Hugging Face model is currently loading on their servers (503). Please retry shortly.")
        else:
            raise RuntimeError(f"HF Inference API returned status {response.status_code}: {response.text}")


async def detect_layout_regions(image_bytes: bytes) -> List[Dict[str, Any]]:
    """
    Accepts image bytes, passes them to Aryn/deformable-detr-DocLayNet model,
    and returns detected bounding boxes and class labels in format:
    [{'bbox': [x1, y1, x2, y2], 'label': str, 'confidence': float}]
    """
    # 1. Open the image to get size
    try:
        pil_image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except Exception as e:
        raise ValueError(f"Invalid image content: {str(e)}")

    raw_results = None
    api_error_msg = ""
    
    # 2. Try Hugging Face Inference API first (always fast and low-resource if it succeeds)
    try:
        print("Attempting Hugging Face Inference API for DocLayNet detection...")
        raw_results = await query_hf_inference_api(image_bytes)
        print("Successfully retrieved layout detection from Hugging Face Inference API.")
    except Exception as api_err:
        import traceback

        print("\n========== HF API ERROR ==========")
        traceback.print_exc()
        print("Exception:", repr(api_err))
        print("==================================\n")

        api_error_msg = repr(api_err)
        print(f"HF API layout detection failed: {api_error_msg}. Attempting local model fallback...")

    # 3. Fallback to local pipeline
    if raw_results is None:
        try:
            pipe = get_local_pipeline()
            raw_results = pipe(pil_image)
            print("Successfully processed layout detection using local model.")
        except Exception as local_err:
            import traceback

            print("\n========== LOCAL MODEL ERROR ==========")
            traceback.print_exc()
            print("Exception type:", type(local_err))
            print("Exception repr:", repr(local_err))
            print("=======================================\n")

            raise

    # 4. Map raw results to uniform bbox [x1, y1, x2, y2]
    mapped_results = []
    for item in raw_results:
        # Check if HF API returned an error list instead of detection objects
        if not isinstance(item, dict):
            continue
            
        box = item.get("box", {})
        score = item.get("score", 0.0)
        label = item.get("label", "unknown")
        
        # Bounding box coords
        x1 = float(box.get("xmin", 0.0))
        y1 = float(box.get("ymin", 0.0))
        x2 = float(box.get("xmax", 0.0))
        y2 = float(box.get("ymax", 0.0))
        
        mapped_results.append({
            "bbox": [x1, y1, x2, y2],
            "label": label,
            "confidence": score
        })
        
    return mapped_results

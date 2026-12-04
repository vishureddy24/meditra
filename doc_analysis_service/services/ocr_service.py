import os
os.environ["FLAGS_use_mkldnn"] = "0"
os.environ["PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT"] = "0"

import io
import base64
import numpy as np
from typing import List, Dict, Any
from PIL import Image

_ocr_client = None

def get_ocr_client():
    """
    Lazily initializes the PaddleOCR client.
    """
    global _ocr_client
    if _ocr_client is None:
        try:
            from paddleocr import PaddleOCR
            print("Initializing PaddleOCR client...")
            # Initialize PaddleOCR client with mkldnn disabled to avoid CPU crashes on Windows
            _ocr_client = PaddleOCR(use_angle_cls=True, lang="en", enable_mkldnn=False)
        except Exception as e:
            raise RuntimeError(f"Failed to initialize PaddleOCR: {str(e)}")
    return _ocr_client


def run_ocr_on_crops(base64_images: List[str]) -> List[Dict[str, Any]]:
    """
    Runs PaddleOCR on a list of base64-encoded image strings.
    
    Returns: List of dicts with extracted 'text' and 'confidence'.
    """
    client = get_ocr_client()
    results = []

    for idx, b64_str in enumerate(base64_images):
        try:
            # 1. Decode base64 image
            img_data = base64.b64decode(b64_str)
            pil_image = Image.open(io.BytesIO(img_data)).convert("RGB")
            
            # 2. Convert to numpy array for PaddleOCR (expects HWC RGB/BGR array)
            img_np = np.array(pil_image)
            
            # 3. Run OCR
            ocr_output = client.predict(img_np)
            
            # 4. Parse OCR output
            text_lines = []
            confidences = []
            
            if ocr_output and isinstance(ocr_output, list):
                # PaddleOCR 3.x returns a list of page dicts/OCRResult objects
                for page in ocr_output:
                    if page is None or not isinstance(page, dict):
                        continue
                    rec_texts = page.get("rec_texts", [])
                    rec_scores = page.get("rec_scores", [])
                    
                    for text, score in zip(rec_texts, rec_scores):
                        clean_text = text.strip() if isinstance(text, str) else str(text).strip()
                        if clean_text:
                            text_lines.append(clean_text)
                            confidences.append(float(score))
                                
            full_text = " ".join(text_lines)
            avg_confidence = float(sum(confidences) / len(confidences)) if confidences else 0.0
            
            results.append({
                "index": idx,
                "text": full_text,
                "confidence": avg_confidence,
                "status": "success"
            })
            
        except Exception as e:
            results.append({
                "index": idx,
                "text": "",
                "confidence": 0.0,
                "status": "error",
                "error": str(e)
            })

    return results

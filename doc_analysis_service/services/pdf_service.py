import io
import base64
from typing import List, Dict, Any

try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False

try:
    from pdf2image import convert_from_bytes
    PDF2IMAGE_AVAILABLE = True
except ImportError:
    PDF2IMAGE_AVAILABLE = False


def convert_pdf_to_png(pdf_bytes: bytes, dpi: int = 150) -> List[Dict[str, Any]]:
    """
    Converts a PDF file (given as bytes) into a list of PNG page images encoded in base64.
    Supports PyMuPDF (preferred) and pdf2image (fallback).
    
    Returns: List of dicts: [{"page": int, "image": str (base64 PNG)}]
    """
    pages_output = []

    if PYMUPDF_AVAILABLE:
        try:
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                # dpi parameter controls resolution. get_pixmap uses matrix to set DPI.
                # zoom factors for matrix are dpi / 72.
                zoom = dpi / 72.0
                mat = fitz.Matrix(zoom, zoom)
                pix = page.get_pixmap(matrix=mat, alpha=False)
                png_data = pix.tobytes("png")
                
                img_str = base64.b64encode(png_data).decode("utf-8")
                pages_output.append({
                    "page": page_num + 1,
                    "image": img_str,
                    "width": pix.width,
                    "height": pix.height
                })
            return pages_output
        except Exception as e:
            # If PyMuPDF fails, we log it and try fallback if available
            print(f"PyMuPDF conversion failed: {str(e)}. Attempting pdf2image fallback...")

    if PDF2IMAGE_AVAILABLE:
        try:
            # convert_from_bytes takes pdf bytes directly
            images = convert_from_bytes(pdf_bytes, dpi=dpi, fmt="png")
            for page_num, img in enumerate(images):
                buffer = io.BytesIO()
                img.save(buffer, format="PNG")
                img_str = base64.b64encode(buffer.getvalue()).decode("utf-8")
                
                pages_output.append({
                    "page": page_num + 1,
                    "image": img_str,
                    "width": img.width,
                    "height": img.height
                })
            return pages_output
        except Exception as e:
            raise RuntimeError(f"All PDF-to-Image conversion methods failed. pdf2image error: {str(e)}")
            
    raise RuntimeError(
        "No PDF conversion libraries available. Please install PyMuPDF (pymupdf) or pdf2image (with poppler)."
    )

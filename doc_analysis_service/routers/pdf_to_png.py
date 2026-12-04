from fastapi import APIRouter, UploadFile, File, HTTPException, status
from services import convert_pdf_to_png

router = APIRouter(tags=["PDF Conversion"])

@router.post("/pdf-to-png", summary="Convert PDF pages to PNG base64 strings")
async def pdf_to_png(
    file: UploadFile = File(..., description="The PDF file to convert")
):
    if not file.filename.lower().endswith(".pdf") and file.content_type != "application/pdf":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is not a PDF."
        )
        
    try:
        pdf_bytes = await file.read()
        if not pdf_bytes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded file is empty."
            )
            
        pages = convert_pdf_to_png(pdf_bytes)
        return {
            "status": "success",
            "page_count": len(pages),
            "pages": pages
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to convert PDF to images: {str(e)}"
        )

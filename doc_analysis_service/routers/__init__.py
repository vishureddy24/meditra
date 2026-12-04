from fastapi import APIRouter
from .pdf_to_png import router as pdf_to_png_router
from .doclaynet_detect import router as doclaynet_detect_router
from .crop_regions import router as crop_regions_router
from .ocr_paddle import router as ocr_paddle_router
from .biobert_extract import router as biobert_extract_router
from .save_records import router as save_records_router

api_router = APIRouter()

api_router.include_router(pdf_to_png_router)
api_router.include_router(doclaynet_detect_router)
api_router.include_router(crop_regions_router)
api_router.include_router(ocr_paddle_router)
api_router.include_router(biobert_extract_router)
api_router.include_router(save_records_router)

__all__ = ["api_router"]

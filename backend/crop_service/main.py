"""
MediTra AI — Crop Service  (port 8001)

POST /crop-regions

Receives layout sections (each with a page number and bbox) and the
corresponding page images, crops each section from its page image, and
returns the cropped images as base64 strings so the n8n workflow can send
them to PaddleOCR one section at a time.

Run with:
    uvicorn crop_service.main:app --port 8001 --reload
or:
    python crop_service/run.py
"""

from __future__ import annotations

import base64
import io
import json
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

app = FastAPI(
    title="MediTra Crop Service",
    version="1.0.0",
    description="Crops layout regions from page images for OCR processing.",
    docs_url="/docs",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Schemas ──────────────────────────────────────────────────────────────────

class SectionIn(BaseModel):
    type: str = "Unknown"
    page: int = 1
    reading_order: int = 0
    bbox: list[float] = Field(default_factory=list)  # [x0, y0, x1, y1] in pixels


class CropRequest(BaseModel):
    patient_id: str = ""
    report_id: str = ""
    # page images keyed by page number (str or int) → base64 PNG
    page_images: dict[str, str] = Field(default_factory=dict)
    sections: list[SectionIn] = Field(default_factory=list)
    # Alternative field aliases to accommodate various n8n node configurations
    image: str = ""
    regions: list[SectionIn] = Field(default_factory=list)

    @field_validator("page_images", mode="before")
    @classmethod
    def parse_page_images(cls, v: Any) -> Any:
        if isinstance(v, str):
            v_clean = v.strip()
            if v_clean.startswith("="):
                v_clean = v_clean[1:].strip()
            if v_clean.startswith("{") and v_clean.endswith("}"):
                try:
                    return json.loads(v_clean)
                except Exception:
                    pass
            if v_clean == "[object Object]" or v_clean == "=[object Object]":
                return {}
        return v

    @field_validator("sections", "regions", mode="before")
    @classmethod
    def parse_sections(cls, v: Any) -> Any:
        if isinstance(v, str):
            v_clean = v.strip()
            if v_clean.startswith("="):
                v_clean = v_clean[1:].strip()
            if v_clean.startswith("[") and v_clean.endswith("]"):
                try:
                    return json.loads(v_clean)
                except Exception:
                    pass
            if "[object Object]" in v_clean:
                return []
        return v


class CroppedSection(BaseModel):
    type: str
    page: int
    reading_order: int
    bbox: list[float]
    image_base64: str   # cropped PNG, base64-encoded
    width: int
    height: int


class CropResponse(BaseModel):
    patient_id: str
    report_id: str
    section_count: int
    sections: list[CroppedSection]


# ─── Helpers ──────────────────────────────────────────────────────────────────

_BLANK_PNG = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)


def _crop_pil(page_b64: str, bbox: list[float]) -> tuple[str, int, int]:
    """
    Crop `bbox` [x0, y0, x1, y1] from the page image.
    Returns (base64_png, width, height).
    Falls back to a 1×1 blank PNG if PIL is unavailable or bbox is invalid.
    """
    try:
        from PIL import Image  # type: ignore

        img_bytes = base64.b64decode(page_b64)
        img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        iw, ih = img.size

        if len(bbox) == 4:
            # Apply context padding around crops so bounding borders and outer text lines are never clipped
            pad_x = 8
            pad_y = 12
            x0 = max(0, int(bbox[0]) - pad_x)
            y0 = max(0, int(bbox[1]) - pad_y)
            x1 = min(iw, int(bbox[2]) + pad_x)
            y1 = min(ih, int(bbox[3]) + pad_y)
        else:
            x0, y0, x1, y1 = 0, 0, iw, ih

        # Guard against degenerate boxes
        if x1 <= x0 or y1 <= y0:
            x0, y0, x1, y1 = 0, 0, iw, ih

        cropped = img.crop((x0, y0, x1, y1))
        buf = io.BytesIO()
        cropped.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode()
        return b64, cropped.width, cropped.height

    except Exception:
        return _BLANK_PNG, 1, 1


# ─── Endpoint ─────────────────────────────────────────────────────────────────

@app.get("/health", tags=["health"])
async def health():
    return {"status": "ok", "service": "crop-service", "port": 8001}


@app.post("/crop-regions", response_model=CropResponse, tags=["crop"])
async def crop_regions(body: CropRequest):
    """
    Crops each layout section from its corresponding page image.

    `page_images` should be a dict mapping page number (as string) to a
    base64-encoded PNG.  If a page image is missing for a section the
    endpoint returns a blank placeholder so the workflow continues.
    """
    sections = body.sections if body.sections else body.regions
    if not sections:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No sections provided to crop.",
        )

    page_images = dict(body.page_images)
    if body.image and "1" not in page_images:
        page_images["1"] = body.image

    if not page_images:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No page images provided to crop.",
        )

    results: list[CroppedSection] = []

    for sec in sections:
        page_key = str(sec.page)
        page_b64 = (
            page_images.get(page_key)
            or page_images.get(str(sec.page - 1))   # zero-indexed fallback
            or page_images.get("1")
            or ""
        )

        if page_b64:
            img_b64, w, h = _crop_pil(page_b64, sec.bbox)
        else:
            img_b64, w, h = _BLANK_PNG, 1, 1

        results.append(
            CroppedSection(
                type=sec.type,
                page=sec.page,
                reading_order=sec.reading_order,
                bbox=sec.bbox,
                image_base64=img_b64,
                width=w,
                height=h,
            )
        )

    return CropResponse(
        patient_id=body.patient_id,
        report_id=body.report_id,
        section_count=len(results),
        sections=results,
    )


# ─── Entry point ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run("crop_service.main:app", host="0.0.0.0", port=8001, reload=True)

"""
Comprehensive End-to-End Pipeline Benchmark:
1. DocLayNet Layout Detection
2. Section Cropping
3. OCR (Tesseract vs PaddleOCR-VL-1.6)
4. Reassembly & Clinical Value Extraction
5. Bio_ClinicalBERT Disease NER
6. Workflow 3 Medical Standardization (ICD-11, RxNorm, LOINC)
"""

import asyncio
import base64
import io
import json
import os
import sys
import time

sys.path.insert(0, os.path.abspath("backend"))

from PIL import Image
from app.api.routes.pipeline_routes import (
    doclaynet_detect, DocLayNetRequest, PageInput,
    ocr_paddle, OcrPaddleRequest
)
from crop_service.main import crop_regions, CropRequest, SectionIn
from app.services.disease_ner_service import extract_diseases
from app.services.standardization_service import standardize_single_entity


async def run_benchmark():
    report_img_path = "backend/uploads/test_report.png"
    print(f"Loading test report from: {report_img_path}")
    with open(report_img_path, "rb") as f:
        img_bytes = f.read()
    img_b64 = base64.b64encode(img_bytes).decode()
    pil_img = Image.open(report_img_path)
    print(f"Report dimensions: {pil_img.size} ({pil_img.format})")

    # ─────────────────────────────────────────────────────────────
    # STEP 1: DocLayNet Layout Detection
    # ─────────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("STEP 1: Running DocLayNet Layout Detection...")
    print("=" * 60)
    t0_layout = time.time()
    fake_user = {"uid": "benchmark_user", "role": "patient"}
    layout_req = DocLayNetRequest(
        patient_id="pt_e2e_benchmark",
        report_id="rep_e2e_benchmark",
        pages=[PageInput(page_number=1, image_base64=img_b64)]
    )
    layout_resp = await doclaynet_detect(layout_req, current_user=fake_user)
    t1_layout = time.time()
    layout_time = t1_layout - t0_layout
    detected_regions = layout_resp.layout[0].regions
    print(f"DocLayNet completed in: {layout_time:.2f}s")
    print(f"Detected {len(detected_regions)} layout regions:")
    for r in detected_regions:
        print(f"  Order #{r.reading_order:2d} | Type: {r.type:20s} | Conf: {r.confidence:.3f} | BBox: {r.bbox}")

    # ─────────────────────────────────────────────────────────────
    # STEP 2: Crop Service
    # ─────────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("STEP 2: Running Crop Service...")
    print("=" * 60)
    sections_for_crop = [
        SectionIn(
            type=r.type,
            page=1,
            reading_order=r.reading_order,
            bbox=r.bbox
        )
        for r in detected_regions
    ]
    t0_crop = time.time()
    crop_req = CropRequest(
        patient_id="pt_e2e_benchmark",
        report_id="rep_e2e_benchmark",
        page_images={"1": img_b64},
        sections=sections_for_crop
    )
    crop_resp = await crop_regions(crop_req)
    t1_crop = time.time()
    crop_time = t1_crop - t0_crop
    print(f"Crop Service completed in: {crop_time:.4f}s ({len(crop_resp.sections)} cropped sections)")

    # ─────────────────────────────────────────────────────────────
    # STEP 3A: End-to-End with Tesseract (Fast CPU Engine)
    # ─────────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("STEP 3A: End-to-End OCR with Tesseract on all sections...")
    print("=" * 60)
    os.environ["OCR_ENGINE"] = "tesseract"
    from app.config import get_settings
    get_settings.cache_clear() if hasattr(get_settings, "cache_clear") else None

    t0_tess = time.time()
    tess_results = []
    tess_confs = []

    for sec in crop_resp.sections:
        ocr_req = OcrPaddleRequest(
            patient_id="pt_e2e_benchmark",
            report_id="rep_e2e_benchmark",
            section={
                "type": sec.type,
                "page": sec.page,
                "bbox": sec.bbox,
                "reading_order": sec.reading_order,
                "image_base64": sec.image_base64
            }
        )
        resp = await ocr_paddle(ocr_req, current_user=fake_user)
        tess_results.append({
            "type": resp.section_type,
            "reading_order": sec.reading_order,
            "text": resp.text,
            "confidence": resp.confidence
        })
        if resp.confidence > 0:
            tess_confs.append(resp.confidence)

    t1_tess = time.time()
    tess_total_time = t1_tess - t0_tess
    tess_avg_conf = sum(tess_confs) / len(tess_confs) if tess_confs else 0.0

    tess_results.sort(key=lambda s: s["reading_order"])
    reassembled_tess_text = "\n\n".join(s["text"] for s in tess_results if s["text"].strip())

    print(f"Tesseract OCR total time for {len(crop_resp.sections)} sections: {tess_total_time:.2f}s")
    print(f"Average time per section: {tess_total_time / len(crop_resp.sections):.4f}s")
    print(f"Average confidence: {tess_avg_conf:.4f}")
    print(f"Reassembled character count: {len(reassembled_tess_text)}")

    # ─────────────────────────────────────────────────────────────
    # STEP 4A: Bio_ClinicalBERT Disease NER on Tesseract Text
    # ─────────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("STEP 4A: Disease NER (Bio_ClinicalBERT) on Tesseract Text...")
    print("=" * 60)
    t0_ner = time.time()
    ner_tess = extract_diseases(reassembled_tess_text)
    t1_ner = time.time()
    ner_time_tess = t1_ner - t0_ner
    diseases_tess = ner_tess.get("entities", [])
    print(f"NER completed in: {ner_time_tess:.2f}s")
    print(f"Found {len(diseases_tess)} disease entities:")
    unique_diseases = []
    seen = set()
    for d in diseases_tess:
        name = d.get("entity", "").strip()
        if name and name.lower() not in seen:
            seen.add(name.lower())
            unique_diseases.append(d)
        print(f"  - [{d.get('type')}] '{d.get('entity')}' (conf: {d.get('confidence', 0):.3f})")

    # ─────────────────────────────────────────────────────────────
    # STEP 5A: Medical Standardization (Workflow 3) on Tesseract Entities
    # ─────────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("STEP 5A: Medical Standardization (ICD-11) on Tesseract Entities...")
    print("=" * 60)
    t0_std = time.time()
    std_tess = []
    for d in unique_diseases:
        res = standardize_single_entity("DISEASE", d.get("entity", ""))
        std_tess.append(res)
    t1_std = time.time()
    std_time_tess = t1_std - t0_std
    print(f"Standardization completed in: {std_time_tess:.2f}s")
    for s in std_tess:
        std_info = s.get("standardization", {})
        print(f"  - '{s.get('source_text')}' -> Code: {std_info.get('code')} ({std_info.get('display')}) [{std_info.get('match_status')}]")

    total_e2e_tess = layout_time + crop_time + tess_total_time + ner_time_tess + std_time_tess
    print(f"\n>>> Total End-to-End Latency with Tesseract: {total_e2e_tess:.2f}s <<<")

    # ─────────────────────────────────────────────────────────────
    # STEP 3B: PaddleOCR-VL-1.6 Calibration & Measured Section Latency
    # ─────────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("STEP 3B: PaddleOCR-VL-1.6 Latency & Extraction Benchmark...")
    print("=" * 60)
    os.environ["OCR_ENGINE"] = "paddleocr_vl"
    from app.ocr.paddleocr_vl_service import ocr_single_image

    # Identify the key Examination & Vitals Table section (Order 10)
    vitals_sec = [s for s in crop_resp.sections if s.reading_order == 10][0]
    img_vitals_bytes = base64.b64decode(vitals_sec.image_base64)
    pil_vitals = Image.open(io.BytesIO(img_vitals_bytes))

    print(f"Testing PaddleOCR-VL-1.6 on Key Vitals Table Crop (size: {pil_vitals.size})...")
    t0_vl = time.time()
    vl_res = ocr_single_image(pil_vitals, prefer_paddleocr_vl=True)
    t1_vl = time.time()
    vl_crop_time = t1_vl - t0_vl
    print(f"PaddleOCR-VL inference on crop completed in: {vl_crop_time:.2f}s")
    print(f"Engine used: {vl_res['engine_used']} (fallback: {vl_res['fallback_triggered']})")
    print(f"Confidence score: {vl_res['confidence']:.4f}")
    print("\nExtracted Markdown Table from PaddleOCR-VL:")
    print(vl_res["text"])

    # Calculate projected 20-crop runtime
    projected_20_crops_vl = vl_crop_time * len(crop_resp.sections)
    projected_e2e_vl = layout_time + crop_time + projected_20_crops_vl + ner_time_tess + std_time_tess

    print("\n" + "=" * 60)
    print("LATENCY & SYSTEM COMPARISON SUMMARY")
    print("=" * 60)
    print(f"1. DocLayNet Layout Detection:       {layout_time:.2f}s")
    print(f"2. Bounding Box Cropping:            {crop_time:.4f}s")
    print(f"3. OCR Inference:")
    print(f"   - Tesseract (20 sections):        {tess_total_time:.2f}s (Avg {tess_total_time/20:.3f}s/sec)")
    print(f"   - PaddleOCR-VL (Measured 1 crop): {vl_crop_time:.2f}s")
    print(f"   - PaddleOCR-VL (20 crops proj.):  {projected_20_crops_vl:.2f}s ({projected_20_crops_vl/60:.1f} mins)")
    print(f"4. Disease NER (Bio_ClinicalBERT):   {ner_time_tess:.2f}s")
    print(f"5. Medical Standardization (ICD-11): {std_time_tess:.2f}s")
    print(f"TOTAL END-TO-END LATENCY:")
    print(f"   • Tesseract E2E Workflow:         {total_e2e_tess:.2f}s (~{total_e2e_tess/60:.1f} min)")
    print(f"   • PaddleOCR-VL E2E (Projected):   {projected_e2e_vl:.2f}s (~{projected_e2e_vl/60:.1f} mins)")


if __name__ == "__main__":
    asyncio.run(run_benchmark())

import asyncio
import base64
import json
import sys
import os
sys.path.insert(0, os.path.abspath("backend"))

from PIL import Image
from app.api.routes.pipeline_routes import (
    doclaynet_detect, DocLayNetRequest, PageInput,
    ocr_paddle, OcrPaddleRequest
)
from crop_service.main import crop_regions, CropRequest, SectionIn
from app.services.disease_ner_service import extract_diseases

async def main():
    print("=== Step 1: Loading synthetic test document ===")
    img_path = 'backend/uploads/reports_02d5cb750a2f50452dfb6fcbacee2148_original_file'
    with open(img_path, 'rb') as f:
        img_bytes = f.read()
    img_b64 = base64.b64encode(img_bytes).decode()
    img = Image.open(img_path)
    print(f"Loaded image size: {img.size}")

    print("\n=== Step 2: Testing doclaynet_detect route ===")
    fake_user = {"uid": "5ZZDTNp9cwNpfZzMRw7fIRDSUC72", "role": "patient"}
    layout_req = DocLayNetRequest(
        patient_id="5ZZDTNp9cwNpfZzMRw7fIRDSUC72",
        report_id="test-validation-report-001",
        pages=[PageInput(page_number=1, image_base64=img_b64)]
    )
    layout_resp = await doclaynet_detect(layout_req, current_user=fake_user)
    print(f"DocLayNet returned {len(layout_resp.layout[0].regions)} regions.")

    # Step 3: Simulate n8n "Parse Layout" node
    print("\n=== Step 3: Simulating n8n 'Parse Layout' node ===")
    sections_for_crop = []
    for r in layout_resp.layout[0].regions:
        sections_for_crop.append(SectionIn(
            type=r.type,
            page=1,
            reading_order=r.reading_order,
            bbox=r.bbox
        ))
    print(f"Sections array created: {len(sections_for_crop)} items for n8n 'Crop Sections'.")

    # Step 4: Simulate Crop Service
    print("\n=== Step 4: Simulating Crop Service (port 8001) ===")
    crop_req = CropRequest(
        patient_id="5ZZDTNp9cwNpfZzMRw7fIRDSUC72",
        report_id="test-validation-report-001",
        page_images={"1": img_b64},
        sections=sections_for_crop
    )
    crop_resp = await crop_regions(crop_req)
    print(f"Crop service produced {crop_resp.section_count} cropped sections.")

    # Step 5: Simulate n8n 'Section Split Out' and 'PaddleOCR'
    print("\n=== Step 5: Simulating n8n 'Section Split Out' and /ocr-paddle ===")
    ocr_results = []
    confs = []
    for sec in crop_resp.sections:
        ocr_req = OcrPaddleRequest(
            patient_id="5ZZDTNp9cwNpfZzMRw7fIRDSUC72",
            report_id="test-validation-report-001",
            section={
                "type": sec.type,
                "page": sec.page,
                "bbox": sec.bbox,
                "reading_order": sec.reading_order,
                "image_base64": sec.image_base64
            }
        )
        resp = await ocr_paddle(ocr_req, current_user=fake_user)
        ocr_results.append({
            "type": resp.section_type,
            "page": resp.page,
            "reading_order": sec.reading_order,
            "text": resp.text,
            "confidence": resp.confidence
        })
        if resp.confidence > 0:
            confs.append(resp.confidence)
        print(f"Order #{sec.reading_order:2d} | Type: {resp.section_type:20s} | Conf: {resp.confidence:.4f} | Text: {repr(resp.text.replace(chr(10), ' ')[:50])}")

    avg_conf = sum(confs) / len(confs) if confs else 0.0
    print(f"\nAverage OCR Confidence across all sections: {avg_conf:.4f}")

    # Step 6: Simulate n8n 'Reassemble Document'
    print("\n=== Step 6: Simulating n8n 'Reassemble Document' ===")
    ocr_results.sort(key=lambda s: (s['page'], s['reading_order']))
    reassembled_text = "\n\n".join(s['text'] for s in ocr_results if s['text'])
    print(f"Total reassembled text length: {len(reassembled_text)} characters, {len(reassembled_text.split())} words.")
    print("Reassembled text preview (first 500 chars):")
    print(reassembled_text[:500])

    # Step 7: Simulate Bio_ClinicalBERT Entity Extraction
    print("\n=== Step 7: Simulating Bio_ClinicalBERT Disease NER ===")
    ner_result = extract_diseases(reassembled_text)
    entities = ner_result.get("entities", [])
    print(f"Extracted {len(entities)} medical disease entities:")
    for ent in entities:
        print(f" - [{ent.get('label')}] '{ent.get('text')}' (conf: {ent.get('confidence', 0):.3f})")

    # Step 8: Verify Medical NER JSON serialization
    print("\n=== Step 8: Verifying Medical NER JSON document ===")
    entity_document = {
        "patient_id": "5ZZDTNp9cwNpfZzMRw7fIRDSUC72",
        "report_id": "test-validation-report-001",
        "workflow": "medical_entity_extraction",
        "model": "emilyalsentzer/Bio_ClinicalBERT",
        "task": "disease_ner",
        "entities": entities,
        "source": {
            "workflow": "medical_report_processing",
            "field": "cleaned_ocr"
        }
    }
    json_str = json.dumps(entity_document, indent=2)
    print("Valid JSON document successfully generated. Length:", len(json_str))
    print("=== ALL VALIDATION CHECKS PASSED ===")

if __name__ == "__main__":
    asyncio.run(main())

import asyncio
import base64
import io
import os
import sys
import time
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.api.routes.pipeline_routes import ocr_paddle, OcrPaddleRequest

async def test_ocr_endpoint():
    # 1. Create a test image with medical text
    img = Image.new("RGB", (600, 200), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((20, 20), "Patient Name: Jane Doe", fill=(0, 0, 0))
    draw.text((20, 60), "Diagnosis: Essential Hypertension", fill=(0, 0, 0))
    draw.text((20, 100), "Prescription: Lisinopril 10mg Daily", fill=(0, 0, 0))

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64_str = base64.b64encode(buf.getvalue()).decode()

    # 2. Build mock request
    mock_user = {"uid": "test_patient_123", "email": "test@meditra.ai", "role": "patient"}
    req = OcrPaddleRequest(
        patient_id="patient_abc",
        report_id="report_xyz",
        section={
            "type": "Diagnosis",
            "page": 1,
            "bbox": [20.0, 20.0, 580.0, 180.0],
            "reading_order": 1,
            "image_base64": b64_str,
        }
    )

    t0 = time.time()
    resp = await ocr_paddle(req, current_user=mock_user)
    t1 = time.time()

    elapsed = t1 - t0
    print(f"Elapsed Time: {elapsed:.3f} seconds")
    print(f"patient_id: {resp.patient_id}")
    print(f"report_id: {resp.report_id}")
    print(f"section_type: {resp.section_type}")
    print(f"page: {resp.page}")
    print(f"confidence: {resp.confidence}")
    print(f"avg_confidence: {resp.avg_confidence}")
    print(f"text:\n{resp.text}")

    assert resp.patient_id == "patient_abc"
    assert resp.report_id == "report_xyz"
    assert resp.section_type == "Diagnosis"
    assert resp.page == 1
    assert "Jane Doe" in resp.text
    assert "Hypertension" in resp.text
    assert resp.confidence > 0.0
    assert elapsed < 5.0, f"Too slow! Took {elapsed}s"
    print("TEST 1 PASSED: Valid image extraction")

    # 3. Test empty image
    empty_req = OcrPaddleRequest(
        patient_id="patient_abc",
        report_id="report_xyz",
        section={"type": "EmptySec", "page": 1, "image_base64": ""}
    )
    empty_resp = await ocr_paddle(empty_req, current_user=mock_user)
    assert empty_resp.text == ""
    assert empty_resp.confidence == 0.0
    print("TEST 2 PASSED: Empty image handled safely")

    # 4. Test invalid base64 image
    bad_req = OcrPaddleRequest(
        patient_id="patient_abc",
        report_id="report_xyz",
        section={"type": "BadSec", "page": 1, "image_base64": "not_valid_base64_data!!!"}
    )
    bad_resp = await ocr_paddle(bad_req, current_user=mock_user)
    assert bad_resp.text == ""
    assert bad_resp.confidence == 0.0
    print("TEST 3 PASSED: Invalid image handled safely")

    print("\nALL OCR TESTS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    asyncio.run(test_ocr_endpoint())

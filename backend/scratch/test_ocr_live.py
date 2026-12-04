import base64
import io
import os
import sys
import time
import requests
import jwt
import concurrent.futures
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.config import get_settings

def test_live_ocr_concurrent():
    settings = get_settings()

    token = jwt.encode(
        {"email": settings.admin_email, "role": "admin", "exp": time.time() + 3600},
        settings.jwt_secret,
        algorithm="HS256"
    )

    sections = [
        ("Patient Information", "Patient: Jane Doe, DOB: 1980-05-12, Gender: Female"),
        ("Doctor Information", "Physician: Dr. Robert Smith MD, License: 492819"),
        ("Diagnosis", "Assessment: Type 2 Diabetes Mellitus with Neuropathy"),
        ("Laboratory Results", "Glucose Fasting: 142 mg/dL, HbA1c: 7.8%"),
        ("Prescription", "Metformin 500mg BID, Glipizide 5mg Daily"),
    ]

    requests_payloads = []
    for stype, text in sections:
        img = Image.new("RGB", (650, 150), color=(255, 255, 255))
        d = ImageDraw.Draw(img)
        d.text((20, 40), text, fill=(0, 0, 0))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode()

        requests_payloads.append({
            "patient_id": "patient_batch_1",
            "report_id": "report_batch_1",
            "section": {
                "type": stype,
                "page": 1,
                "bbox": [0, 0, 650, 150],
                "reading_order": 0,
                "image_base64": b64
            }
        })

    url = "http://127.0.0.1:8080/api/v1/ocr-paddle"
    cookies = {"admin_session": token}

    def send_one(payload):
        t0 = time.time()
        r = requests.post(url, json=payload, cookies=cookies, timeout=15)
        dt = time.time() - t0
        return r, dt

    print("Sending 5 concurrent section requests to /api/v1/ocr-paddle...")
    start_total = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        results = list(executor.map(send_one, requests_payloads))
    total_time = time.time() - start_total

    print(f"\nAll 5 requests completed in total {total_time:.3f}s!")
    for idx, (res, dt) in enumerate(results):
        data = res.json()
        print(f"[{idx+1}/5] Section: {data.get('section_type')} | Code: {res.status_code} | Latency: {dt:.3f}s | Confidence: {data.get('confidence')} | Text: {repr(data.get('text')[:35])}")
        assert res.status_code == 200
        assert data.get("text")
        assert data.get("confidence") > 0.0

    assert total_time < 10.0, f"Total batch time {total_time}s exceeded 10 seconds!"
    print(f"\n>>> 5/5 CONCURRENT SECTIONS TEST PASSED in {total_time:.3f}s (well within n8n 60s limit)! <<<")

if __name__ == "__main__":
    test_live_ocr_concurrent()

import requests
import json
import base64
from PIL import Image
import io

# Create a small dummy base64 test image
img = Image.new("RGB", (200, 200), color=(255, 255, 255))
buf = io.BytesIO()
img.save(buf, format="PNG")
b64_str = base64.b64encode(buf.getvalue()).decode("utf-8")

payload = {
    "patient_id": "test_patient_123",
    "patient_name": "Test Patient",
    "report_id": "test_report_456",
    "page_images": {
        "1": b64_str
    },
    "sections": [
        {
            "id": 1,
            "page_number": 1,
            "label": "Text",
            "box_2d": [10, 10, 100, 100],
            "confidence": 0.95
        }
    ]
}

try:
    resp = requests.post("http://127.0.0.1:8001/crop-regions", json=payload, timeout=10)
    print("Crop Service Status:", resp.status_code)
    data = resp.json()
    print("Success:", data.get("success"))
    print("Cropped sections count:", len(data.get("sections", [])))
except Exception as e:
    print("Error calling Crop Service:", e)

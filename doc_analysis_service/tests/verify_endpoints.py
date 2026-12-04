import io
import json
import base64
import sys
from pathlib import Path
from PIL import Image, ImageDraw

try:
    import httpx
except ImportError:
    print("Error: 'httpx' is required to run verification tests. Please install it using: pip install httpx")
    sys.exit(1)

# Ensure local imports work or setup paths
sys.path.append(str(Path(__file__).parent.parent))

BASE_URL = "http://localhost:8000"
CROP_SERVICE_URL = "http://localhost:8001"

def create_mock_pdf() -> bytes:
    """Creates a simple single-page PDF containing text using PyMuPDF if available."""
    try:
        import fitz
        doc = fitz.open()
        page = doc.new_page(width=595, height=842) # A4 size
        page.insert_text((72, 72), "Medical Report\n\nPatient Name: John Doe\nDiagnosis: Hypertension\nPrescription: Lisinopril 10mg once daily\nDosage: 10mg", fontsize=12)
        pdf_bytes = doc.write()
        print("Created mock PDF using PyMuPDF.")
        return pdf_bytes
    except Exception as e:
        print(f"Could not use PyMuPDF to create mock PDF: {e}. Writing a dummy text file renamed to .pdf...")
        # Fallback to a dummy PDF header/content
        return b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n3 0 obj\n<< /Type /Page /Parent 2 0 R /Resources << >> /MediaBox [0 0 595 842] >>\nendobj\nxref\n0 4\n0000000000 65535 f\n0000000009 00000 n\n0000000056 00000 n\n0000000111 00000 n\ntrailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n190\n%%EOF\n"

def create_mock_image() -> bytes:
    """Creates a mock document image with a header and text."""
    img = Image.new("RGB", (500, 500), color="white")
    draw = ImageDraw.Draw(img)
    # Draw simple boxes simulating text blocks
    draw.rectangle([20, 20, 480, 60], fill="lightgrey", outline="black")
    draw.text((30, 30), "PATIENT SUMMARY REPORT", fill="black")
    
    draw.rectangle([20, 100, 480, 250], fill="white", outline="black")
    draw.text((30, 110), "Diagnosis: Acute Bronchitis\nPrescription: Amoxicillin\nDosage: 500mg three times daily", fill="black")
    
    img_byte_arr = io.BytesIO()
    img.save(img_byte_arr, format="PNG")
    print("Created mock PNG image.")
    return img_byte_arr.getvalue()

async def test_pdf_to_png(client: httpx.AsyncClient) -> str:
    print("\n--- Testing POST /pdf-to-png ---")
    pdf_bytes = create_mock_pdf()
    files = {"file": ("report.pdf", pdf_bytes, "application/pdf")}
    
    response = await client.post(f"{BASE_URL}/pdf-to-png", files=files)
    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"Success! Pages converted: {data.get('page_count')}")
        if data.get("pages"):
            print("First page base64 string sample (first 50 chars):", data["pages"][0]["image"][:50])
            return data["pages"][0]["image"]
    else:
        print(f"Error: {response.text}")
    return ""

async def test_doclaynet_detect(client: httpx.AsyncClient, image_bytes: bytes):
    print("\n--- Testing POST /doclaynet-detect ---")
    files = {"file": ("page.png", image_bytes, "image/png")}
    
    response = await client.post(f"{BASE_URL}/doclaynet-detect", files=files)
    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"Success! Regions detected: {data.get('regions_count')}")
        print("Detected regions:", json.dumps(data.get("regions"), indent=2))
        return data.get("regions", [])
    else:
        print(f"Error: {response.text}")
    return []

async def test_crop_regions(client: httpx.AsyncClient, image_bytes: bytes, service_url: str):
    print(f"\n--- Testing POST {service_url}/crop-regions ---")
    files = {"image": ("source.png", image_bytes, "image/png")}
    regions = [
        {"type": "Header", "bbox": [15.0, 15.0, 485.0, 65.0]},
        {"type": "Text", "bbox": [15.0, 95.0, 485.0, 255.0]}
    ]
    data = {"regions": json.dumps(regions)}
    
    response = await client.post(f"{service_url}/crop-regions", files=files, data=data)
    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        res_data = response.json()
        print(f"Success! Cropped sections: {len(res_data.get('cropped_sections', []))}")
        crops = []
        for sec in res_data.get("cropped_sections", []):
            print(f"- Type: {sec['type']}, Bbox: {sec['bbox']}, Image base64 sample: {sec['image'][:50]}")
            crops.append(sec["image"])
        return crops
    else:
        print(f"Error: {response.text}")
    return []

async def test_ocr_paddle(client: httpx.AsyncClient, base64_crops: list):
    print("\n--- Testing POST /ocr-paddle ---")
    payload = {"images": base64_crops}
    
    response = await client.post(f"{BASE_URL}/ocr-paddle", json=payload)
    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print("Success! OCR Extracted text results:")
        for res in data.get("results", []):
            print(f"Index {res['index']} ({res['status']}): Text: '{res['text']}', Confidence: {res['confidence']:.2f}")
    else:
        print(f"Error: {response.text}")

async def test_biobert_extract(client: httpx.AsyncClient):
    print("\n--- Testing POST /biobert-extract ---")
    sample_text = "The patient John Doe was diagnosed with Hypertension. Prescription is Lisinopril. Dosage: 10mg once daily."
    payload = {"text": sample_text}
    
    response = await client.post(f"{BASE_URL}/biobert-extract", json=payload)
    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print("Success! Extracted medical entities:")
        print(json.dumps(data.get("entities"), indent=2))
    else:
        print(f"Error: {response.text}")

async def main():
    async with httpx.AsyncClient() as client:
        image_bytes = create_mock_image()
        
        # 1. Test PDF conversion
        page1_b64 = await test_pdf_to_png(client)
        
        # Use page1_b64 for layout detection if successful, otherwise use our mock image
        test_img_bytes = base64.b64decode(page1_b64) if page1_b64 else image_bytes
        
        # 2. Test Layout Detection
        regions = await test_doclaynet_detect(client, test_img_bytes)
        
        # 3. Test Crop Regions (on main service)
        base64_crops = await test_crop_regions(client, test_img_bytes, BASE_URL)
        
        # 4. Test Crop Regions (on standalone crop microservice)
        try:
            await test_crop_regions(client, test_img_bytes, CROP_SERVICE_URL)
        except Exception as e:
            print(f"\nStandalone crop service check failed (is it running on 8001?): {e}")
            
        # 5. Test PaddleOCR
        if base64_crops:
            await test_ocr_paddle(client, base64_crops)
        else:
            print("\nSkipping OCR test because no cropped regions were returned.")
            
        # 6. Test BioBERT Named Entity Extraction
        await test_biobert_extract(client)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())

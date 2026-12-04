import asyncio
import base64
import sys
import os
sys.path.insert(0, os.path.abspath("."))

from app.api.routes.pipeline_routes import doclaynet_detect, DocLayNetRequest, PageInput

async def main():
    file_path = 'uploads/reports_02d5cb750a2f50452dfb6fcbacee2148_original_file'
    with open(file_path, 'rb') as f:
        img_b64 = base64.b64encode(f.read()).decode()

    req = DocLayNetRequest(
        patient_id="5ZZDTNp9cwNpfZzMRw7fIRDSUC72",
        report_id="test-validation-report-001",
        pages=[PageInput(page_number=1, image_base64=img_b64)]
    )

    fake_user = {"uid": "5ZZDTNp9cwNpfZzMRw7fIRDSUC72", "role": "patient"}
    resp = await doclaynet_detect(req, current_user=fake_user)

    print(f"Status: SUCCESS")
    print(f"Report ID: {resp.report_id}")
    print(f"Page count: {resp.page_count}")
    page1 = resp.layout[0]
    print(f"Page 1 regions count: {len(page1.regions)}")
    
    clinical_types = ["Patient Information", "Doctor Information", "Diagnosis", "Laboratory Results", "Prescription"]
    clinical_found = [r for r in page1.regions if r.type in clinical_types]
    unclassified_found = [r for r in page1.regions if r.type not in clinical_types]

    print(f"\n--- Detected Regions ({len(page1.regions)}) ---")
    for r in page1.regions:
        print(f"Order #{r.reading_order:2d} | Type: {r.type:20s} | Conf: {r.confidence:.4f} | Bbox: {r.bbox}")

    print(f"\nClinical Regions: {len(clinical_found)}, Unclassified Regions: {len(unclassified_found)}")

if __name__ == "__main__":
    asyncio.run(main())

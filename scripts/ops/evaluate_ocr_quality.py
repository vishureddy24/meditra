import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
import fitz, pytesseract, re, numpy as np, cv2
from PIL import Image
from app.ocr.paddleocr_vl_service import run_tesseract_ocr, clean_medical_ocr_text
from app.api.routes.pipeline_routes import _classify_heading

def levenshtein_distance(s1, s2):
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)
    if len(s2) == 0:
        return len(s1)
    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row
    return previous_row[-1]

def calculate_cer(ref: str, hyp: str) -> float:
    ref_clean = re.sub(r'\s+', ' ', ref).strip().lower()
    hyp_clean = re.sub(r'\s+', ' ', hyp).strip().lower()
    if not ref_clean:
        return 0.0 if not hyp_clean else 1.0
    dist = levenshtein_distance(ref_clean, hyp_clean)
    return round(min(1.0, dist / max(1, len(ref_clean))), 4)

def calculate_wer(ref: str, hyp: str) -> float:
    ref_words = re.sub(r'[^\w\s]', '', ref.lower()).split()
    hyp_words = re.sub(r'[^\w\s]', '', hyp.lower()).split()
    if not ref_words:
        return 0.0 if not hyp_words else 1.0
    dist = levenshtein_distance(ref_words, hyp_words)
    return round(min(1.0, dist / max(1, len(ref_words))), 4)

def main():
    print("=================================================================")
    print(" MediTra AI — Comprehensive OCR Quality Audit & Validation")
    print("=================================================================")

    # 1. Section Heading Classification
    headings = [
        ("Patient Information", "Patient Information"),
        ("Clinical Summary", "Clinical Summary"),
        ("Presenting Complaints", "Presenting Complaints"),
        ("Medical History", "Medical History"),
        ("Examination", "Examination"),
        ("Laboratory Results", "Laboratory Results"),
        ("Assessment", "Assessment"),
        ("Plan", "Plan"),
        ("Prescription", "Prescription"),
        ("Doctor Information", "Doctor Information")
    ]
    correct = sum(1 for raw, exp in headings if _classify_heading(raw) == exp)
    print(f"\n1. Section Classification Accuracy: {correct}/{len(headings)} ({correct/len(headings)*100:.1f}%)")
    for raw, exp in headings:
        res = _classify_heading(raw)
        print(f"   '{raw}' -> '{res}' [{'MATCH' if res == exp else 'FAIL'}]")

    # 2. Per-Section Ground Truth & Evaluation
    # Crops bounding boxes on 552x937 screenshot
    img_screen = Image.open('backend/uploads/test_report.png').convert('RGB')
    w, h = img_screen.size

    sections = {
        "Patient Information": {
            "bbox": (62, 61, 491, 165),
            "type": "Patient Information",
            "gt": "Patient Name N Viswa Vardhan Reddy Patient ID TEST-P001 Report ID TEST-RPT-001 Date of Report 26 September 2026 Age / Sex 22 years / Male"
        },
        "Clinical Summary": {
            "bbox": (int(w * 0.05), 174, int(w * 0.95), 235),
            "type": "Clinical Summary",
            "gt": "This synthetic report is designed to test a document-processing application. The fictional patient presents with a history suggestive of hypertension and type 2 diabetes mellitus. The report also records hyperlipidemia and obesity as additional clinical entities for natural-language processing tests."
        },
        "Presenting Complaints": {
            "bbox": (int(w * 0.05), 238, int(w * 0.95), 285),
            "type": "Presenting Complaints",
            "gt": "The patient reports intermittent fatigue, increased thirst, and occasional headaches over the previous three weeks. No acute chest pain or shortness of breath is reported."
        },
        "Medical History": {
            "bbox": (int(w * 0.05), 291, int(w * 0.95), 350),
            "type": "Medical History",
            "gt": "Known conditions documented in this synthetic record include essential hypertension, type 2 diabetes mellitus, hyperlipidemia, and obesity. There is no documented history of chronic kidney disease, myocardial infarction, or stroke in this fictional report."
        },
        "Examination Table": {
            "bbox": (62, 355, 491, 474),
            "type": "Examination",
            "gt": "Blood Pressure 148/94 mmHg Heart Rate 82 bpm Temperature 98.4 F BMI 29.8 kg/m General Examination Alert and oriented; no acute distress"
        },
        "Laboratory Results Table": {
            "bbox": (61, 495, 491, 646),
            "type": "Laboratory Results",
            "gt": "Fasting Blood Glucose 142 mg/dL Elevated HbA1c 7.4 % Elevated Total Cholesterol 226 mg/dL Elevated LDL Cholesterol 148 mg/dL Elevated HDL Cholesterol 43 mg/dL Within expected range Triglycerides 176 mg/dL Elevated Serum Creatinine 0.9 mg/dL Within expected range"
        },
        "Assessment": {
            "bbox": (int(w * 0.05), 654, int(w * 0.95), 845),
            "type": "Assessment",
            "gt": "1. Essential hypertension. 2. Type 2 diabetes mellitus with suboptimal glycemic control. 3. Hyperlipidemia. 4. Obesity."
        },
        "Plan": {
            "bbox": (int(w * 0.05), 850, int(w * 0.95), 905),
            "type": "Plan",
            "gt": "This section is intentionally synthetic and is included only to create realistic text for application testing. A real clinical assessment, diagnosis, or treatment plan should be made by a qualified healthcare professional."
        }
    }

    print("\n2. Per-Section Baseline vs Enhanced OCR Evaluation (Low-Resolution Screen Capture):")
    print(f"   {'Section Name':<28} | {'Raw Baseline CER':<16} | {'Enhanced CER':<14} | {'Raw WER':<10} | {'Enhanced WER'}")
    print("   " + "-" * 85)

    tot_raw_cer, tot_enh_cer, tot_raw_wer, tot_enh_wer = 0, 0, 0, 0

    for sec_name, data in sections.items():
        crop = img_screen.crop(data["bbox"])
        # Baseline raw OCR
        raw_ocr = pytesseract.image_to_string(crop).strip()
        # Enhanced OCR
        enh_ocr, conf, _ = run_tesseract_ocr(crop, section_type=data["type"])

        gt = data["gt"]
        cer_b = calculate_cer(gt, raw_ocr)
        wer_b = calculate_wer(gt, raw_ocr)
        cer_e = calculate_cer(gt, enh_ocr)
        wer_e = calculate_wer(gt, enh_ocr)

        tot_raw_cer += cer_b
        tot_enh_cer += cer_e
        tot_raw_wer += wer_b
        tot_enh_wer += wer_e

        print(f"   {sec_name:<28} | {cer_b*100:>14.2f}% | {cer_e*100:>12.2f}% | {wer_b*100:>8.2f}% | {wer_e*100:>10.2f}%")

    n = len(sections)
    print("   " + "-" * 85)
    print(f"   {'AVERAGE':<28} | {tot_raw_cer/n*100:>14.2f}% | {tot_enh_cer/n*100:>12.2f}% | {tot_raw_wer/n*100:>8.2f}% | {tot_enh_wer/n*100:>10.2f}%")

    # 3. Native 300 DPI PDF Pipeline Evaluation
    print("\n3. Native 300 DPI PDF Pipeline Evaluation (High-Resolution DPI=300):")
    doc = fitz.open('backend/uploads/reports_b830f31c2a1c9fd7ddeb2057532bb35c_original_file')
    p1 = doc[0].get_pixmap(dpi=300)
    p2 = doc[1].get_pixmap(dpi=300)
    img_p1 = Image.open(fitz.io.BytesIO(p1.tobytes('png')))
    img_p2 = Image.open(fitz.io.BytesIO(p2.tobytes('png')))
    t300_1 = pytesseract.image_to_string(img_p1)
    t300_2 = pytesseract.image_to_string(img_p2)
    full_300 = t300_1 + " " + t300_2

    cer_300 = calculate_cer(" ".join(d["gt"] for d in sections.values()), full_300)
    wer_300 = calculate_wer(" ".join(d["gt"] for d in sections.values()), full_300)
    print(f"   300 DPI Full Document -> Overall CER: {cer_300*100:.2f}% | Overall WER: {wer_300*100:.2f}%")

    # 4. Critical Errors Verified:
    # A. Patient ID
    has_test_p001_raw = "test-p001" in raw_ocr.lower()
    enh_patient, _, _ = run_tesseract_ocr(img_screen.crop(sections["Patient Information"]["bbox"]), section_type="Patient Information")
    has_test_p001_enh = "test-p001" in enh_patient.lower()
    print("\n4. Specific Defect Resolutions Verified:")
    print(f"   - Patient ID (TEST-P001) in Raw Baseline:     {'FOUND' if has_test_p001_raw else 'MISSED'}")
    print(f"   - Patient ID (TEST-P001) in Enhanced OCR:    {'FOUND' if has_test_p001_enh else 'MISSED'}")

    # B. LOL vs LDL Cholesterol
    lab_raw = pytesseract.image_to_string(img_screen.crop(sections["Laboratory Results Table"]["bbox"])).lower()
    lab_enh, _, _ = run_tesseract_ocr(img_screen.crop(sections["Laboratory Results Table"]["bbox"]), section_type="Laboratory Results")
    print(f"   - 'LOL Cholesterol' in Raw Baseline:          {'PRESENT (Corrupted)' if 'lol' in lab_raw or 'wol' in lab_raw else 'ABSENT'}")
    print(f"   - 'LDL Cholesterol' in Enhanced OCR:         {'CORRECTED' if 'ldl cholesterol' in lab_enh.lower() else 'NOT FOUND'}")

    # C. Examination Table Vitals
    exam_raw = pytesseract.image_to_string(img_screen.crop(sections["Examination Table"]["bbox"])).lower()
    exam_enh, _, _ = run_tesseract_ocr(img_screen.crop(sections["Examination Table"]["bbox"]), section_type="Examination")
    has_bp_raw = "148/94" in exam_raw
    has_bp_enh = "148/94" in exam_enh
    has_hr_raw = "82" in exam_raw
    has_hr_enh = "82" in exam_enh
    print(f"   - Blood Pressure (148/94 mmHg) Baseline:     {'FOUND' if has_bp_raw else 'CORRUPTED/MISSING'}")
    print(f"   - Blood Pressure (148/94 mmHg) Enhanced:     {'RECOVERED' if has_bp_enh else 'MISSING'}")
    print(f"   - Heart Rate (82 bpm) Baseline:              {'FOUND' if has_hr_raw else 'CORRUPTED/MISSING'}")
    print(f"   - Heart Rate (82 bpm) Enhanced:              {'RECOVERED' if has_hr_enh else 'MISSING'}")

if __name__ == "__main__":
    main()

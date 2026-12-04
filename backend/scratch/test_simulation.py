import base64
import io
from PIL import Image
import pytesseract
from transformers import pipeline

# Load image
img_path = 'backend/uploads/reports_02d5cb750a2f50452dfb6fcbacee2148_original_file'
img = Image.open(img_path).convert('RGB')
w, h = img.size

# 1. Run DocLayNet
print("1. Loading DocLayNet...")
pipe = pipeline('object-detection', model='Aryn/deformable-detr-DocLayNet', device=-1)
raw_dets = pipe(img)
sorted_dets = sorted(raw_dets, key=lambda r: (r['box']['ymin'], r['box']['xmin']))

def classify_heading(text: str) -> str | None:
    t = text.lower()
    if any(k in t for k in ['patient information', 'patient details', 'patient demographics', 'patient name', 'patient id']):
        return 'Patient Information'
    if any(k in t for k in ['doctor information', 'physician', 'attending doctor', 'consultant', 'doctor details']):
        return 'Doctor Information'
    if any(k in t for k in ['diagnosis', 'assessment', 'clinical impression', 'impression', 'provisional diagnosis']):
        return 'Diagnosis'
    if any(k in t for k in ['laboratory results', 'lab results', 'investigation', 'laboratory tests', 'test results', 'pathology']):
        return 'Laboratory Results'
    if any(k in t for k in ['prescription', 'medications', 'prescribed medicines', 'rx', 'treatment plan']):
        return 'Prescription'
    return None

current_label = 'Unclassified'
sections = []

for order, det in enumerate(sorted_dets):
    b = det['box']
    box = [round(float(b['xmin']), 1), round(float(b['ymin']), 1), round(float(b['xmax']), 1), round(float(b['ymax']), 1)]
    category = det['label']
    score = float(det['score'])

    crop = img.crop((max(0, int(box[0])), max(0, int(box[1])), min(w, int(box[2])), min(h, int(box[3]))))
    crop_2x = crop.resize((crop.width * 2, crop.height * 2), Image.Resampling.LANCZOS).convert('L')
    ocr_txt = pytesseract.image_to_string(crop_2x).strip()

    if category in ['Section-header', 'Title']:
        matched = classify_heading(ocr_txt)
        current_label = matched if matched else 'Unclassified'
        label_to_assign = current_label
    elif category == 'Table':
        matched = classify_heading(ocr_txt)
        label_to_assign = matched if matched else current_label
    else:
        label_to_assign = current_label

    sections.append({
        'type': label_to_assign,
        'bbox': box,
        'confidence': round(score, 3),
        'reading_order': order,
        'category': category,
        'ocr_preview': ocr_txt
    })

print(f"\n2. DocLayNet produced {len(sections)} sections:")
clinical_count = 0
unclassified_count = 0
for s in sections:
    is_clin = s['type'] in ['Patient Information', 'Doctor Information', 'Diagnosis', 'Laboratory Results', 'Prescription']
    if is_clin:
        clinical_count += 1
    else:
        unclassified_count += 1
    print(f"#{s['reading_order']:2d} | Type: {s['type']:20s} | DocLayNet: {s['category']:15s} | Bbox: {s['bbox']}")

print(f"\nClinical sections: {clinical_count}, Unclassified sections: {unclassified_count}")

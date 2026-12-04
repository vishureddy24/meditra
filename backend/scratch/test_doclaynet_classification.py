import io
import re
from PIL import Image
import pytesseract
from transformers import pipeline

img_path = 'backend/uploads/reports_02d5cb750a2f50452dfb6fcbacee2148_original_file'
img = Image.open(img_path).convert('RGB')
w, h = img.size

print("Initializing pipeline...")
pipe = pipeline('object-detection', model='Aryn/deformable-detr-DocLayNet', device=-1)
raw_dets = pipe(img)
sorted_dets = sorted(raw_dets, key=lambda r: (r['box']['ymin'], r['box']['xmin']))

def classify_heading(text: str) -> str | None:
    t = text.lower()
    if any(k in t for k in ['patient information', 'patient details', 'patient demographics', 'patient name', 'patient id']):
        return 'Patient Information'
    if any(k in t for k in ['doctor information', 'physician', 'attending doctor', 'consultant']):
        return 'Doctor Information'
    if any(k in t for k in ['diagnosis', 'assessment', 'clinical impression', 'impression', 'provisional diagnosis']):
        return 'Diagnosis'
    if any(k in t for k in ['laboratory results', 'lab results', 'investigation', 'laboratory tests', 'test results', 'pathology']):
        return 'Laboratory Results'
    if any(k in t for k in ['prescription', 'medications', 'prescribed medicines', 'rx', 'treatment plan']):
        return 'Prescription'
    return None

current_label = 'Unclassified'
processed_regions = []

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
        if matched:
            label_to_assign = matched
        else:
            label_to_assign = current_label
    else:
        label_to_assign = current_label

    processed_regions.append({
        'order': order,
        'category': category,
        'type': label_to_assign,
        'bbox': box,
        'confidence': round(score, 3),
        'ocr_sample': ocr_txt.replace('\n', ' ')[:60]
    })

print(f"Total regions: {len(processed_regions)}")
for p in processed_regions:
    print(f"#{p['order']:2d} | DocLayNet: {p['category']:15s} | MediTra Type: {p['type']:20s} | Bbox: {p['bbox']} | Text: {p['ocr_sample']}")

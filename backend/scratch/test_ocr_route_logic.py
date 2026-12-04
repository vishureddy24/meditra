from PIL import Image
import pytesseract
from transformers import pipeline

img_path = 'backend/uploads/reports_02d5cb750a2f50452dfb6fcbacee2148_original_file'
img = Image.open(img_path).convert('RGB')
w, h = img.size

pipe = pipeline('object-detection', model='Aryn/deformable-detr-DocLayNet', device=-1)
raw_dets = pipe(img)
sorted_dets = sorted(raw_dets, key=lambda r: (r['box']['ymin'], r['box']['xmin']))

def run_ocr(crop_img):
    cw, ch = crop_img.size
    if cw <= 0 or ch <= 0:
        return "", 0.0
    scale = 2.0 if max(cw, ch) < 2000 else 1.0
    if scale > 1.0:
        proc = crop_img.resize((int(cw * scale), int(ch * scale)), Image.Resampling.LANCZOS).convert('L')
    else:
        proc = crop_img.convert('L')
    
    txt = pytesseract.image_to_string(proc).strip()
    if not txt:
        alt = pytesseract.image_to_string(proc, config='--psm 11').strip()
        if alt:
            txt = alt
            
    data = pytesseract.image_to_data(proc, output_type=pytesseract.Output.DICT)
    confs = [float(c) for c in data.get('conf', []) if float(c) > 0]
    conf = round(sum(confs)/len(confs)/100.0, 4) if confs else (0.85 if txt else 0.0)
    return txt, conf

for idx, det in enumerate(sorted_dets):
    b = det['box']
    box = (max(0, int(b['xmin'])), max(0, int(b['ymin'])), min(w, int(b['xmax'])), min(h, int(b['ymax'])))
    crop = img.crop(box)
    t, c = run_ocr(crop)
    label = det['label']
    print(f"#{idx:2d} | {label:15s} | Bbox: {box} | Conf: {c:.4f} | Text: {repr(t.replace(chr(10), ' ')[:60])}")

from PIL import Image
import pytesseract
from transformers import pipeline

img_path = 'backend/uploads/reports_02d5cb750a2f50452dfb6fcbacee2148_original_file'
img = Image.open(img_path).convert('RGB')
w, h = img.size

pipe = pipeline('object-detection', model='Aryn/deformable-detr-DocLayNet', device=-1)
raw_dets = pipe(img)
sorted_dets = sorted(raw_dets, key=lambda r: (r['box']['ymin'], r['box']['xmin']))

for idx, det in enumerate(sorted_dets):
    b = det['box']
    box = [max(0, int(b['xmin'])), max(0, int(b['ymin'])), min(w, int(b['xmax'])), min(h, int(b['ymax']))]
    crop = img.crop(box)
    if crop.width > 0 and crop.height > 0:
        crop_2x = crop.resize((crop.width * 2, crop.height * 2), Image.Resampling.LANCZOS).convert('L')
        txt = pytesseract.image_to_string(crop_2x).strip()
        data = pytesseract.image_to_data(crop_2x, output_type=pytesseract.Output.DICT)
        confs = [float(c) for c in data.get('conf', []) if float(c) > 0]
        avg_c = round(sum(confs)/len(confs)/100.0, 4) if confs else 0.0
    else:
        txt = ""
        avg_c = 0.0
    label = det['label']
    print(f"#{idx:2d} | {label:15s} | Bbox: {box} | Conf: {avg_c:.4f} | Text: {repr(txt[:60])}")

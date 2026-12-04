from PIL import Image
import pytesseract

img_path = 'backend/uploads/reports_02d5cb750a2f50452dfb6fcbacee2148_original_file'
orig = Image.open(img_path).convert('RGB')
w, h = orig.size
im_2x = orig.resize((w*2, h*2), Image.Resampling.LANCZOS)

data = pytesseract.image_to_data(im_2x, output_type=pytesseract.Output.DICT)
lines = {}
for i in range(len(data['text'])):
    txt = data['text'][i].strip()
    if not txt:
        continue
    top = data['top'][i] // 2  # scale back to 1x coordinates
    height = data['height'][i] // 2
    block_num = data['block_num'][i]
    par_num = data['par_num'][i]
    line_num = data['line_num'][i]
    key = (block_num, par_num, line_num)
    if key not in lines:
        lines[key] = {'text': [], 'top': top, 'bottom': top + height}
    lines[key]['text'].append(txt)

sorted_lines = sorted(lines.values(), key=lambda x: x['top'])
for v in sorted_lines:
    full_line = ' '.join(v['text'])
    print(f"y=[{v['top']:3d} - {v['bottom']:3d}]: {full_line}")

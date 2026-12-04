import sys, time
from PIL import Image
sys.path.insert(0, 'backend')
from app.ocr.paddleocr_vl_service import run_tesseract_ocr

img = Image.new('RGB', (400, 100), color=(255, 255, 255))
t0 = time.time()
res = run_tesseract_ocr(img)
print("Tesseract finished in:", time.time() - t0, "seconds!")
print("Result:", res)

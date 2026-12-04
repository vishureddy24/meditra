import time
from PIL import Image
import os
import sys

sys.path.insert(0, 'backend')
from app.ocr.paddleocr_vl_service import ocr_single_image

# Create a small dummy image with some text
img = Image.new("RGB", (300, 100), color=(255, 255, 255))

print("Testing ocr_single_image with prefer_paddleocr_vl=True...")
start_t = time.time()
try:
    res = ocr_single_image(img, prefer_paddleocr_vl=True)
    print("Elapsed:", time.time() - start_t)
    print("Result:", res)
except Exception as e:
    print("Error:", e)

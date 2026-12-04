import os
import time
os.environ['FLAGS_use_mkldnn'] = '0'
os.environ['FLAGS_enable_pir_api'] = '0'
os.environ['PADDLE_DISABLE_MKLDNN'] = '1'
import torch
from PIL import Image as PILImage
from paddleocr import PaddleOCRVL

img = PILImage.open('backend/uploads/test_report.png')
# Crop just the examination vitals table: [61, 370, 490, 472]
w, h = img.size
# Let's crop a small section
crop = img.crop((50, 350, 500, 480))
crop_path = 'backend/scratch/test_crop.png'
crop.save(crop_path)

print(f"Crop size: {crop.size}")
print("Initializing PaddleOCRVL...")
t0 = time.time()
pipeline = PaddleOCRVL(pipeline_version='v1.6', use_queues=False)
t1 = time.time()
print(f"Initialized in {t1 - t0:.2f}s")

print(f"Running inference on cropped section ({crop_path})...")
t2 = time.time()
output = pipeline.predict(crop_path, use_queues=False)
t3 = time.time()
print(f"Cropped section inference completed in {t3 - t2:.2f}s!")

res = output[0]
print("\n--- res.markdown ---")
print(getattr(res, 'markdown', ''))
print("\n--- parsing_res_list ---")
for p in res.get('parsing_res_list', []):
    print(p)

print("\n--- layout_det_res boxes ---")
layout = res.get('layout_det_res', {})
for b in layout.get('boxes', []):
    print(b)

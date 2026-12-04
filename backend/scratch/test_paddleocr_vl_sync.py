import os
import time
os.environ['FLAGS_use_mkldnn'] = '0'
os.environ['FLAGS_enable_pir_api'] = '0'
os.environ['PADDLE_DISABLE_MKLDNN'] = '1'
import torch
from paddleocr import PaddleOCRVL

img_path = 'backend/uploads/test_report.png'

print("Initializing PaddleOCRVL(pipeline_version='v1.6', use_queues=False)...")
pipeline = PaddleOCRVL(pipeline_version='v1.6', use_queues=False)

print(f"\nRunning inference on {img_path} with use_queues=False...")
try:
    output = pipeline.predict(img_path, use_queues=False)
    print("Inference success! Output count:", len(output))
    for res in output:
        res.print()
except Exception as e:
    import traceback
    traceback.print_exc()

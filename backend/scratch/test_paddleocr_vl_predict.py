import os
import time
os.environ['FLAGS_use_mkldnn'] = '0'
os.environ['FLAGS_enable_pir_api'] = '0'
os.environ['PADDLE_DISABLE_MKLDNN'] = '1'
import torch
from paddleocr import PaddleOCRVL

img_path = 'backend/uploads/test_report.png'

print("Initializing PaddleOCRVL(pipeline_version='v1.6')...")
t0 = time.time()
pipeline = PaddleOCRVL(pipeline_version='v1.6')
t1 = time.time()
print(f"Pipeline ready in {t1 - t0:.2f}s")

print(f"\nRunning inference on {img_path}...")
t2 = time.time()
output = pipeline.predict(img_path)
t3 = time.time()
print(f"Inference completed in {t3 - t2:.2f}s!")

for page_idx, res in enumerate(output):
    print(f"\n--- Result Page {page_idx + 1} ---")
    print("Keys in result:", res.keys() if hasattr(res, 'keys') else dir(res))
    
    parsing_res = res.get('parsing_res_list', [])
    print(f"Total parsing blocks: {len(parsing_res)}")
    for i, blk in enumerate(parsing_res):
        label = getattr(blk, 'label', 'unknown')
        bbox = getattr(blk, 'bbox', None)
        content = getattr(blk, 'content', '')
        print(f"Block #{i:2d} | Label: {label:15s} | Bbox: {bbox} | Content: {repr(content.replace(chr(10), ' ')[:70])}")
        
    md = getattr(res, 'markdown', None) or res.get('markdown', '')
    if md:
        print("\n--- Markdown preview (first 500 chars) ---")
        print(md[:500])

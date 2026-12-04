import os
os.environ['FLAGS_use_mkldnn'] = '0'
os.environ['FLAGS_enable_pir_api'] = '0'
os.environ['PADDLE_DISABLE_MKLDNN'] = '1'
import torch
from paddleocr import PaddleOCRVL

pipeline = PaddleOCRVL(pipeline_version='v1.6', use_queues=False)
output = pipeline.predict('backend/uploads/test_report.png', use_queues=False)
res = output[0]
print("Type of res:", type(res))
print("Available attributes/methods:", [a for a in dir(res) if not a.startswith('_')])
if hasattr(res, 'keys'):
    print("Dict keys:", list(res.keys()))

import os
os.environ['FLAGS_use_mkldnn'] = '0'
os.environ['FLAGS_enable_pir_api'] = '0'
import torch
from paddleocr import PaddleOCRVL

try:
    print('Testing PaddleOCRVL(pipeline_version="v1.6")...')
    p = PaddleOCRVL(pipeline_version='v1.6')
    print('Successfully initialized PaddleOCRVL!')
    print('Predict method:', p.predict)
except Exception as e:
    import traceback
    traceback.print_exc()

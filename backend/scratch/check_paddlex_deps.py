import importlib.util
from packaging.requirements import Requirement
import importlib.metadata

missing = []
for r_str in importlib.metadata.requires('paddlex'):
    if 'extra == "ocr"' in r_str or "extra == 'ocr'" in r_str:
        req = Requirement(r_str.split(';')[0].strip())
        name = req.name.replace('-', '_')
        spec = importlib.util.find_spec(name)
        if spec is None:
            # Check alternative module names
            alt_names = {
                'opencv_contrib_python': 'cv2',
                'beautifulsoup4': 'bs4',
                'python_bidi': 'bidi',
                'scikit_learn': 'sklearn',
            }
            alt = alt_names.get(name)
            if alt and importlib.util.find_spec(alt):
                continue
            missing.append(req.name)
print('Missing ocr packages:', missing)

import sys, base64, urllib.request, json
sys.path.insert(0, 'backend')
from app.config import get_settings

s = get_settings()
auth = base64.b64encode(f"{s.loinc_username}:{s.loinc_password}".encode()).decode()
url = f"{s.loinc_search_url}?query=Glucose&rows=2"
req = urllib.request.Request(url, headers={"Authorization": f"Basic {auth}", "Accept": "application/json"})
try:
    with urllib.request.urlopen(req, timeout=10) as r:
        raw = r.read().decode()
        data = json.loads(raw)
        print("Data type:", type(data))
        if isinstance(data, dict):
            print("Keys:", list(data.keys()))
            for k in data:
                val = data[k]
                if isinstance(val, list):
                    print(f"List key '{k}' has {len(val)} items")
                    if val:
                        print("First item keys:", list(val[0].keys()) if isinstance(val[0], dict) else type(val[0]))
                        if isinstance(val[0], dict):
                            print("Sample fields of item 0:", {k2: val[0][k2] for k2 in list(val[0].keys())[:8]})
                elif isinstance(val, dict):
                    print(f"Dict key '{k}' has keys: {list(val.keys())}")
                else:
                    print(f"Key '{k}': {val}")
except Exception as e:
    print("Error:", e)

import sys
sys.path.insert(0, 'backend')
import json
import urllib.request
import urllib.parse
from app.config import get_settings

s = get_settings()
base_url = s.rxnorm_api_base

for q in ["cold medicine", "pain reliever", "flu"]:
    approx_url = f"{base_url}approximateTerm.json?term={urllib.parse.quote(q)}&maxEntries=5"
    req = urllib.request.Request(approx_url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode())
        candidates = data.get("approximateGroup", {}).get("candidate", [])
        print(f"Query '{q}' candidates count: {len(candidates)}")
        for c in candidates[:3]:
            print("  candidate:", c.get("rxcui"), c.get("name"), "score:", c.get("score"))

import sys
sys.path.insert(0, 'backend')
import re
import urllib.parse
import urllib.request
import base64
import json
from app.config import get_settings

s = get_settings()
auth = base64.b64encode(f"{s.loinc_username}:{s.loinc_password}".encode()).decode()

def clean_solr_query(q: str) -> str:
    cleaned = re.sub(r'[\+\-\&\|\!\(\)\{\}\[\]\^\"~\*\?\:\\/]', ' ', q)
    return " ".join(cleaned.split())

for test_term in [
    "Glucose",
    "Hemoglobin A1c",
    "Glucose [Mass/volume] in Blood",
    "Potassium [Moles/volume] in Serum or Plasma",
    "Lipid Panel",
    "Complete blood count (CBC)"
]:
    q_clean = clean_solr_query(test_term)
    url = f"{s.loinc_search_url}?query={urllib.parse.quote(q_clean)}&rows=3"
    req = urllib.request.Request(url, headers={"Authorization": f"Basic {auth}", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.loads(r.read().decode())
            results = data.get("Results") or data.get("results") or []
            print(f"Term: '{test_term}' (cleaned: '{q_clean}') -> {len(results)} matches")
            if results:
                top = results[0]
                code = top.get("LOINC_NUM") or top.get("code")
                name = top.get("LONG_COMMON_NAME") or top.get("DisplayName") or top.get("SHORTNAME")
                print(f"   Top: LOINC {code} - {name}")
    except Exception as e:
        print(f"Term: '{test_term}' failed: {e}")

import sys
sys.path.insert(0, 'backend')
import json
import urllib.request
import urllib.parse
from app.config import get_settings
from app.services.icd11_service import get_who_access_token

token = get_who_access_token()
print("Token acquired successfully:", bool(token))
settings = get_settings()

for q in ["Type 2 diabetes", "Hypertension", "xyznonexistentdisease123"]:
    search_url = f"{settings.who_icd_search_url}?q={urllib.parse.quote(q)}"
    req = urllib.request.Request(
        search_url,
        headers={
            "Authorization": f"Bearer {token}",
            "API-Version": "v2",
            "Accept": "application/json",
            "Accept-Language": "en"
        }
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode())
        entities = data.get("destinationEntities", [])
        print(f"Query: '{q}' -> {len(entities)} destinationEntities")
        if entities:
            print("  Top entity keys:", list(entities[0].keys()))
            print("  Top code:", entities[0].get("theCode"), "title:", entities[0].get("title"), "score:", entities[0].get("score"))
            if len(entities) > 1:
                print("  Second code:", entities[1].get("theCode"), "title:", entities[1].get("title"), "score:", entities[1].get("score"))

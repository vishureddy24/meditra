import urllib.request
import urllib.error
import json

print("--- 1. Testing Canonical Endpoint POST /api/ml/extract-diseases ---")
req1 = urllib.request.Request(
    'http://127.0.0.1:8080/api/ml/extract-diseases',
    data=json.dumps({"text": "Patient presents with type 2 diabetes mellitus."}).encode(),
    headers={"Content-Type": "application/json"}
)
res1 = urllib.request.urlopen(req1)
print(f"Status: {res1.status}")
print(f"Response: {res1.read().decode()}\n")

print("--- 2. Testing Removed Alias Endpoint POST /api/v1/ml/extract-diseases ---")
req2 = urllib.request.Request(
    'http://127.0.0.1:8080/api/v1/ml/extract-diseases',
    data=json.dumps({"text": "test"}).encode(),
    headers={"Content-Type": "application/json"}
)
try:
    urllib.request.urlopen(req2)
except urllib.error.HTTPError as err:
    print(f"Status: {err.code} (Correctly removed / 404 Not Found)")

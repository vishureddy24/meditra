import urllib.request
import urllib.error

url = 'http://127.0.0.1:8080/api/v1/ocr-paddle'
# Test 1: n8n JSON stringified with leading =
payload1 = b'=\n"{\\"patient_id\\": \\"P-1001\\", \\"report_id\\": \\"R-1001\\", \\"section\\": {\\"type\\": \\"Diagnosis\\", \\"page\\": \\"=1\\"}}"'

req = urllib.request.Request(url, data=payload1, headers={'Content-Type': 'application/json'}, method='POST')
try:
    resp = urllib.request.urlopen(req)
    print("TEST 1 SUCCESS:", resp.status, resp.read().decode())
except urllib.error.HTTPError as e:
    print("TEST 1 STATUS:", e.code, e.read().decode())

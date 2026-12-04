"""Small API smoke-test cases; real predictions require a trained model."""
CASES = [
    "Patient has diabetes mellitus.",
    "History includes diabetes and hypertension.",
    "No disease was reported.",
    "Diabetes was monitored; diabetes remains controlled.",
    "The patient with chronic kidney disease reports no new symptoms.",
    "",
    "History: sickle-cell disease (HbS) -- stable.",
]

if __name__ == "__main__":
    import json
    import urllib.error
    import urllib.request
    for text in CASES:
        request = urllib.request.Request("http://127.0.0.1:8001/extract/entities", data=json.dumps({"text": text}).encode(), headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request) as response:
                print(json.dumps({"input": text, "output": json.load(response)}, indent=2))
        except urllib.error.HTTPError as error:
            print(json.dumps({"input": text, "status": error.code, "detail": error.read().decode()}, indent=2))

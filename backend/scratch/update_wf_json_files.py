import json

for path in ['Medical Report Processing Agent.json', 'n8n/Medical Report Processing Agent.json']:
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        for n in data.get('nodes', []):
            if n.get('name') == 'Crop Sections':
                n['parameters']['jsonBody'] = "={{ $json }}"
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
        print('Updated', path)
    except Exception as e:
        print(f"Error on {path}: {e}")

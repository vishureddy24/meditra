import json

for path in ['Medical Report Processing Agent.json', 'n8n/Medical Report Processing Agent.json']:
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    for n in data.get('nodes', []):
        if n.get('name') == 'Crop Sections':
            n['parameters']['jsonBody'] = (
                "={{ JSON.stringify({\n"
                "  patient_id: $json.patient_id,\n"
                "  patient_name: $json.patient_name || '',\n"
                "  report_id: $json.report_id,\n"
                "  page_images: $json.page_images,\n"
                "  sections: $json.sections\n"
                "}) }}"
            )
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)
    print('Updated', path)

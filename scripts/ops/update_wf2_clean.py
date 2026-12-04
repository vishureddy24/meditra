import sqlite3, json, datetime

wf_file = 'Medical Entity Extraction Agent (1).json'
with open(wf_file, 'r', encoding='utf-8') as f:
    wf = json.load(f)

for node in wf['nodes']:
    if node['name'] == 'Prepare NER Text':
        node['parameters']['jsCode'] = """const item = $input.first().json;
const text = String(item.cleaned_ocr || item.text || '').trim();
return [{
  json: {
    patient_id: item.patient_id,
    patient_name: item.patient_name || '',
    report_id: item.report_id,
    cleaned_ocr: item.cleaned_ocr,
    raw_ocr: item.raw_ocr,
    layout: item.layout,
    metadata: item.metadata,
    structured_json: item.structured_json,
    text: text,
    ner_payload: {
      text: text
    }
  }
}];
"""
        print('Updated Prepare NER Text code')

    if node['name'] == 'Medical NER API':
        node['parameters']['jsonBody'] = '={{ $json.ner_payload }}'
        print('Updated Medical NER API jsonBody to ={{ $json.ner_payload }}')

with open(wf_file, 'w', encoding='utf-8') as f:
    json.dump(wf, f, indent=2)

print('Updated Medical Entity Extraction Agent (1).json')

# Sync to database.sqlite
db_path = r'C:\Users\vishu\.n8n\database.sqlite'
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

nodes_json = json.dumps(wf['nodes'])
conns_json = json.dumps(wf['connections'])
now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]

cursor.execute('''
    UPDATE workflow_entity
    SET nodes = ?, connections = ?, updatedAt = ?
    WHERE id = ?
''', (nodes_json, conns_json, now, 'GAsBRVATYDiLJ4eG'))

conn.commit()
print('Rows affected in DB:', cursor.rowcount)
conn.close()
print('Successfully synced Workflow 2 to database!')

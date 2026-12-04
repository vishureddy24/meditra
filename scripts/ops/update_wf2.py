import sqlite3, json, datetime

wf_file = 'Medical Entity Extraction Agent (1).json'
with open(wf_file, 'r', encoding='utf-8') as f:
    wf = json.load(f)

for node in wf['nodes']:
    if node['name'] == 'Medical NER API':
        node['parameters']['jsonBody'] = '={\n  "text": {{ JSON.stringify($json.text || $json.cleaned_ocr || "") }}\n}'
        print('Updated Medical NER API jsonBody')

with open(wf_file, 'w', encoding='utf-8') as f:
    json.dump(wf, f, indent=2)

print('Updated Medical Entity Extraction Agent (1).json file')

# Now update in database.sqlite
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

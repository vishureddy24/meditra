import sqlite3
import json

conn = sqlite3.connect(r'C:\Users\vishu\.n8n\database.sqlite')
cursor = conn.cursor()
cursor.execute('SELECT id, nodes FROM workflow_entity WHERE id = ?', ('BOytz1yxw3qdsdAv',))
row = cursor.fetchone()
if row:
    nodes = json.loads(row[1])
    for n in nodes:
        if n.get('name') == 'Crop Sections':
            print('Current jsonBody:', repr(n.get('parameters', {}).get('jsonBody')))
            n['parameters']['jsonBody'] = (
                "={{ JSON.stringify({\n"
                "  patient_id: $json.patient_id,\n"
                "  patient_name: $json.patient_name || '',\n"
                "  report_id: $json.report_id,\n"
                "  page_images: $json.page_images,\n"
                "  sections: $json.sections\n"
                "}) }}"
            )
            print('New jsonBody:', repr(n['parameters']['jsonBody']))
    cursor.execute('UPDATE workflow_entity SET nodes = ? WHERE id = ?', (json.dumps(nodes), 'BOytz1yxw3qdsdAv'))
    conn.commit()
    print('Updated BOytz1yxw3qdsdAv successfully!')
conn.close()

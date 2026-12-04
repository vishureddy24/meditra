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
            print('Old Crop Sections jsonBody:', repr(n.get('parameters', {}).get('jsonBody')))
            n['parameters']['jsonBody'] = "={{ $json }}"
            print('New Crop Sections jsonBody:', repr(n['parameters']['jsonBody']))
    cursor.execute('UPDATE workflow_entity SET nodes = ? WHERE id = ?', (json.dumps(nodes), 'BOytz1yxw3qdsdAv'))
    conn.commit()
    print('Updated BOytz1yxw3qdsdAv successfully in SQLite!')

# Also update any other workflow with Crop Sections if exists
cursor.execute('SELECT id, name, nodes FROM workflow_entity')
for row in cursor.fetchall():
    if row[0] != 'BOytz1yxw3qdsdAv':
        nodes = json.loads(row[2])
        changed = False
        for n in nodes:
            if n.get('name') == 'Crop Sections':
                print(f"Updating Crop Sections in {row[1]} ({row[0]})")
                n['parameters']['jsonBody'] = "={{ $json }}"
                changed = True
        if changed:
            cursor.execute('UPDATE workflow_entity SET nodes = ? WHERE id = ?', (json.dumps(nodes), row[0]))
            conn.commit()

conn.close()

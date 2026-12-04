import sqlite3, json

conn = sqlite3.connect(r'C:\Users\vishu\.n8n\database.sqlite')
cursor = conn.cursor()
cursor.execute("SELECT connections, nodes FROM workflow_entity WHERE id = 'GpzhqY4gjsmTANXL'")
row = cursor.fetchone()
conns = json.loads(row[0])
nodes = json.loads(row[1])

print('Workflow 3 node names:', [n['name'] for n in nodes])
print('Workflow 3 connections:')
print(json.dumps(conns, indent=2))

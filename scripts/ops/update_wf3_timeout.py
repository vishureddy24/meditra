import sqlite3, json, datetime

db_path = r'C:\Users\vishu\.n8n\database.sqlite'
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]

cursor.execute("SELECT nodes, connections FROM workflow_entity WHERE id = 'GpzhqY4gjsmTANXL'")
row = cursor.fetchone()
nodes = json.loads(row[0])
conns = row[1]

for n in nodes:
    if n['name'] == 'Call FastAPI Standardization.':
        n['parameters']['options']['timeout'] = 120000
        print('Updated timeout to 120000')

nodes_json = json.dumps(nodes)

cursor.execute('''
    UPDATE workflow_entity
    SET nodes = ?, updatedAt = ?
    WHERE id = 'GpzhqY4gjsmTANXL'
''', (nodes_json, now))

cursor.execute('''
    UPDATE workflow_history
    SET nodes = ?, updatedAt = ?
    WHERE workflowId = 'GpzhqY4gjsmTANXL'
''', (nodes_json, now))

conn.commit()
conn.close()
print('Successfully updated Workflow 3 timeout!')

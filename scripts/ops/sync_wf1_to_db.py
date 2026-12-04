import sqlite3, json, datetime

db_path = r'C:\Users\vishu\.n8n\database.sqlite'

with open('Medical Report Processing Agent.json', 'r', encoding='utf-8') as f:
    wf = json.load(f)

nodes_json = json.dumps(wf['nodes'])
conns_json = json.dumps(wf['connections'])
now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Check current workflow
cursor.execute('SELECT id, name FROM workflow_entity WHERE id = ?', ('BOytz1yxw3qdsdAv',))
row = cursor.fetchone()
print('Found in DB:', row)

# Update workflow nodes and connections
cursor.execute('''
    UPDATE workflow_entity
    SET nodes = ?, connections = ?, updatedAt = ?
    WHERE id = ?
''', (nodes_json, conns_json, now, 'BOytz1yxw3qdsdAv'))

conn.commit()
print(f'Rows affected: {cursor.rowcount}')

# Verify update
cursor.execute('SELECT nodes, connections FROM workflow_entity WHERE id = ?', ('BOytz1yxw3qdsdAv',))
v_nodes, v_conns = cursor.fetchone()
v_nodes_list = json.loads(v_nodes)
v_conns_dict = json.loads(v_conns)
print(f'Verified: {len(v_nodes_list)} nodes in DB')
print('Check Pipeline Result in DB:', any(n['name'] == 'Check Pipeline Result' for n in v_nodes_list))
print('Trigger Medical Entity Extraction conns in DB:', v_conns_dict.get('Trigger Medical Entity Extraction'))
print('Check Pipeline Result conns in DB:', v_conns_dict.get('Check Pipeline Result'))

conn.close()
print('Database sync completed successfully!')

import sqlite3, json, datetime

db_path = r'C:\Users\vishu\.n8n\database.sqlite'
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]

# 1. Update Workflow 1 (BOytz1yxw3qdsdAv)
with open('Medical Report Processing Agent.json', 'r', encoding='utf-8') as f:
    wf1 = json.load(f)

nodes1_json = json.dumps(wf1['nodes'])
conns1_json = json.dumps(wf1['connections'])

# Update workflow_entity
cursor.execute('''
    UPDATE workflow_entity
    SET nodes = ?, connections = ?, updatedAt = ?
    WHERE id = ?
''', (nodes1_json, conns1_json, now, 'BOytz1yxw3qdsdAv'))
print(f'Workflow 1 workflow_entity updated: {cursor.rowcount} rows')

# Update workflow_history for both versionId and activeVersionId
cursor.execute('''
    UPDATE workflow_history
    SET nodes = ?, connections = ?, updatedAt = ?
    WHERE workflowId = ?
''', (nodes1_json, conns1_json, now, 'BOytz1yxw3qdsdAv'))
print(f'Workflow 1 workflow_history updated: {cursor.rowcount} rows')

# 2. Update Workflow 2 (GAsBRVATYDiLJ4eG)
with open('Medical Entity Extraction Agent (1).json', 'r', encoding='utf-8') as f:
    wf2 = json.load(f)

nodes2_json = json.dumps(wf2['nodes'])
conns2_json = json.dumps(wf2['connections'])

# Update workflow_entity
cursor.execute('''
    UPDATE workflow_entity
    SET nodes = ?, connections = ?, updatedAt = ?
    WHERE id = ?
''', (nodes2_json, conns2_json, now, 'GAsBRVATYDiLJ4eG'))
print(f'Workflow 2 workflow_entity updated: {cursor.rowcount} rows')

# Update workflow_history
cursor.execute('''
    UPDATE workflow_history
    SET nodes = ?, connections = ?, updatedAt = ?
    WHERE workflowId = ?
''', (nodes2_json, conns2_json, now, 'GAsBRVATYDiLJ4eG'))
print(f'Workflow 2 workflow_history updated: {cursor.rowcount} rows')

conn.commit()
conn.close()
print('ALL WORKFLOWS SYNCED IN BOTH ENTITY AND HISTORY TABLES!')

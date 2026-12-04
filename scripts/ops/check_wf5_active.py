import sqlite3, json

conn = sqlite3.connect(r'C:\Users\vishu\.n8n\database.sqlite')
cursor = conn.cursor()
cursor.execute("SELECT id, name, active, versionId, activeVersionId FROM workflow_entity WHERE id = 'FinalPersistenceAgent'")
print(cursor.fetchall())

cursor.execute("SELECT versionId, workflowId FROM workflow_history WHERE workflowId = 'FinalPersistenceAgent'")
print(cursor.fetchall())

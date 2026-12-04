import sqlite3, json

conn = sqlite3.connect(r'C:\Users\vishu\.n8n\database.sqlite')
cursor = conn.cursor()
cursor.execute("SELECT id, name, versionId, activeVersionId FROM workflow_entity")
for r in cursor.fetchall():
    print(r)

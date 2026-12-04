import sqlite3

conn = sqlite3.connect(r'C:\Users\vishu\.n8n\database.sqlite')
cursor = conn.cursor()
cursor.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name LIKE '%workflow%'")
for r in cursor.fetchall():
    print(r[0])

cursor.execute("SELECT id, name, versionId, activeVersionId, versionCounter FROM workflow_entity")
for r in cursor.fetchall():
    print(r)

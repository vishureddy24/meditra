import sqlite3, datetime

conn = sqlite3.connect(r'C:\Users\vishu\.n8n\database.sqlite')
cursor = conn.cursor()

now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]

cursor.execute('''
    INSERT OR REPLACE INTO shared_workflow (workflowId, projectId, role, createdAt, updatedAt)
    VALUES ('FinalPersistenceAgent', 'xBuPZ5OGp8vgT40f', 'workflow:owner', ?, ?)
''', (now, now))

conn.commit()
conn.close()
print('Added FinalPersistenceAgent to shared_workflow successfully!')

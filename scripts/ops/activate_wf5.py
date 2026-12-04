import sqlite3, json, datetime

db_path = r'C:\Users\vishu\.n8n\database.sqlite'
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]

cursor.execute("SELECT id, name, nodes, connections, versionId FROM workflow_entity WHERE id = 'FinalPersistenceAgent'")
row = cursor.fetchone()
wid, wname, nodes, conns, vid = row

# 1. Update workflow_entity
cursor.execute('''
    UPDATE workflow_entity
    SET active = 1, activeVersionId = ?, updatedAt = ?
    WHERE id = 'FinalPersistenceAgent'
''', (vid, now))

# 2. Insert into workflow_history if not present
cursor.execute("SELECT COUNT(*) FROM workflow_history WHERE versionId = ?", (vid,))
count = cursor.fetchone()[0]

if count == 0:
    cursor.execute('''
        INSERT INTO workflow_history (versionId, workflowId, authors, createdAt, updatedAt, nodes, connections, name, autosaved, description, nodeGroups)
        VALUES (?, ?, 'owner', ?, ?, ?, ?, ?, 0, '', '[]')
    ''', (vid, wid, now, now, nodes, conns, wname))
    print('Inserted row into workflow_history for FinalPersistenceAgent')
else:
    cursor.execute('''
        UPDATE workflow_history
        SET nodes = ?, connections = ?, updatedAt = ?
        WHERE versionId = ?
    ''', (nodes, conns, now, vid))
    print('Updated row in workflow_history for FinalPersistenceAgent')

conn.commit()
conn.close()
print('FinalPersistenceAgent is now active and in workflow_history!')

import sqlite3, json, datetime

db_path = r'C:\Users\vishu\.n8n\database.sqlite'
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]

cursor.execute("SELECT id, name, nodes, connections, activeVersionId FROM workflow_entity")
workflows = cursor.fetchall()

for wid, wname, nodes, conns, activeVersionId in workflows:
    print(f'Syncing {wname} ({wid})...')
    # Update all history entries for this workflow
    cursor.execute('''
        UPDATE workflow_history
        SET nodes = ?, connections = ?, updatedAt = ?
        WHERE workflowId = ?
    ''', (nodes, conns, now, wid))
    print(f'  Updated {cursor.rowcount} rows in workflow_history for {wid}')

conn.commit()
conn.close()
print('All workflow_history entries now match workflow_entity exactly!')

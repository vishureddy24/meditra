import sqlite3, json

conn = sqlite3.connect(r'C:\Users\vishu\.n8n\database.sqlite')
cursor = conn.cursor()
cursor.execute("SELECT nodes FROM workflow_history WHERE versionId = 'b90bd0c0-cb62-4c93-8994-f20539663217'")
row = cursor.fetchone()
if row:
    nodes = json.loads(row[0])
    for n in nodes:
        if n['name'] == 'Call FastAPI Standardization.':
            print('Timeout in history b90bd0c0:', n['parameters']['options'])

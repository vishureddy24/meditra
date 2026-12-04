import sqlite3, json

conn = sqlite3.connect(r'C:\Users\vishu\.n8n\database.sqlite')
cursor = conn.cursor()
cursor.execute("SELECT connections FROM workflow_history WHERE versionId = 'b90bd0c0-cb62-4c93-8994-f20539663217'")
row = cursor.fetchone()
conns = json.loads(row[0])
print('Connections in workflow_history b90bd0c0:')
print(json.dumps(conns, indent=2))

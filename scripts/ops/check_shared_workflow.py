import sqlite3

conn = sqlite3.connect(r'C:\Users\vishu\.n8n\database.sqlite')
cursor = conn.cursor()
cursor.execute("SELECT * FROM shared_workflow")
for r in cursor.fetchall():
    print(r)

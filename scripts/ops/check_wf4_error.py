import sqlite3, json

conn = sqlite3.connect(r'C:\Users\vishu\.n8n\database.sqlite')
cursor = conn.cursor()
cursor.execute("SELECT data FROM execution_data WHERE executionId = 210")
row = cursor.fetchone()
items = json.loads(row[0])

def deref(x, depth=0):
    if depth > 10:
        return '...'
    if isinstance(x, str) and x.isdigit() and int(x) < len(items):
        return deref(items[int(x)], depth + 1)
    if isinstance(x, dict):
        return {k: deref(v, depth + 1) for k, v in x.items()}
    if isinstance(x, list):
        return [deref(v, depth + 1) for v in x]
    return x

# Look at items[2]
print('resultData in 210:')
print(json.dumps(deref(items[2]), indent=2)[:1000])

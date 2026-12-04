import sqlite3

conn = sqlite3.connect("backend/data/processed/medication_safety.db")
cur = conn.cursor()

# Find two known drugs in ddi_interactions that don't have a pair between them
cur.execute("SELECT DISTINCT drug_min FROM ddi_interactions LIMIT 20")
drugs = [r[0] for r in cur.fetchall()]
for d1 in drugs:
    for d2 in drugs:
        if d1 < d2:
            cur.execute("SELECT COUNT(*) FROM ddi_interactions WHERE drug_min = ? AND drug_max = ?", (d1, d2))
            if cur.fetchone()[0] == 0:
                print(f"Verified non-interacting pair: ('{d1}', '{d2}')")
                break
    else:
        continue
    break

conn.close()

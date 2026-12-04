import sqlite3, json

conn = sqlite3.connect(r'C:\Users\vishu\.n8n\database.sqlite')
cursor = conn.cursor()

cursor.execute("SELECT id, name, nodes, connections FROM workflow_entity WHERE id IN ('BOytz1yxw3qdsdAv', 'GAsBRVATYDiLJ4eG', 'GpzhqY4gjsmTANXL', 'LOMFVXTjuf6V42oK', 'FinalPersistenceAgent')")

for wid, wname, nodes_str, conns_str in cursor.fetchall():
    nodes = json.loads(nodes_str)
    conns = json.loads(conns_str)
    node_names = {n['name'] for n in nodes}
    print(f'Checking {wname} ({len(node_names)} nodes)...')
    dangling = []
    for src, targets in conns.items():
        if src not in node_names:
            dangling.append(f'Source missing: {src}')
        for branch in targets.get('main', []):
            for link in branch:
                dst = link.get('node')
                if dst not in node_names:
                    dangling.append(f'{src} -> missing dst: {dst}')
    if dangling:
        print(f'  DANGLING IN {wname}:', dangling)
    else:
        print(f'  OK - All connections valid!')

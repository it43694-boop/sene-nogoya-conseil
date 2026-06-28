import sqlite3
import os

db_path = os.path.join(os.path.dirname(__file__), '..', 'db.sqlite3')
db_path = os.path.normpath(db_path)
print('DB path:', db_path)
if not os.path.exists(db_path):
    print('DB not found')
    raise SystemExit(1)

conn = sqlite3.connect(db_path)
cur = conn.cursor()

# Try join auth_user and vendor table
try:
    cur.execute("SELECT au.id, au.username, au.is_staff, au.is_superuser, v.nom_boutique, v.user_id FROM auth_user au JOIN agroshop_clients_vendeur v ON v.user_id = au.id ORDER BY au.id;")
    rows = cur.fetchall()
    print('Found', len(rows), 'linked vendor users')
    for r in rows:
        print('id:', r[0], 'username:', r[1], 'is_staff:', r[2], 'is_superuser:', r[3], 'vendor:', r[4], 'user_id_fk:', r[5])
except Exception as e:
    print('Join query failed:', e)
    print('\nDump auth_user rows (first 20):')
    try:
        for row in cur.execute('SELECT id, username, is_staff, is_superuser FROM auth_user LIMIT 20'):
            print(row)
    except Exception as e2:
        print('Failed auth_user dump:', e2)

# Also find any vendors without user link
try:
    cur.execute("SELECT id, code_vendeur, nom_boutique, user_id FROM agroshop_clients_vendeur WHERE user_id IS NOT NULL LIMIT 50")
    vrows = cur.fetchall()
    print('\nVendeur rows with user_id not null (count', len(vrows), ')')
    for vr in vrows:
        print(vr)
except Exception as e:
    print('Vendeur select failed:', e)

conn.close()

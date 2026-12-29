import sqlite3
import hashlib
conn = sqlite3.connect('data/master/master.sqlite3')
cur = conn.cursor()
cur.execute('SELECT * FROM users')
with open('out.txt', 'w') as f:
    for row in cur.fetchall():
        f.write(str(row) + '\n')
    f.write("---\n")
    cur.execute("SELECT password_hash FROM users WHERE email='sharv@techco.com'")
    row = cur.fetchone()
    if row:
        f.write("DB HASH: " + row[0] + '\n')
    f.write("TEST HASH: " + hashlib.sha256("secure123".encode()).hexdigest() + '\n')

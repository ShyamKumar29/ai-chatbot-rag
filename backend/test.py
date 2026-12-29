from master_db import init_master_db, add_tenant, add_user

# Initialize master DB
init_master_db()

# Add tenants
add_tenant("tenant001", "TechCo")
add_tenant("tenant002", "DataFlow")
add_tenant("tenant003", "PixelDyn")

# Add users with correct tenant_id and password hash
add_user(
    name="Sharv",
    email="sharv@techco.com",
    password="secure123",
    tenant_id="tenant001",
    position="Dev"
)


add_user(
    name="Aishu",
    email="aishu@dataflow.com",
    password="mypass",
    tenant_id="tenant002",
    position="Analyst"
)

add_user(
    name="Vik",
    email="vik@pixeldyn.com",
    password="vik321",
    tenant_id="tenant003",
    position="Designer"
)

print("✅ Users and tenants seeded successfully!")

import sqlite3, hashlib
email = "vik@pixeldyn.com"
password = "vik321"

print("sha256:", hashlib.sha256(password.encode()).hexdigest())

conn = sqlite3.connect("data/master/master.sqlite3")
cur = conn.cursor()
cur.execute("SELECT user_id, tenant_id, password_hash FROM users WHERE email=?", (email,))
print(cur.fetchone())
conn.close()
import sqlite3
import os
import hashlib

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MASTER_DB_PATH = os.path.join(BASE_DIR, "data", "master", "master.sqlite3")
os.makedirs(os.path.dirname(MASTER_DB_PATH), exist_ok=True)


# MASTER_DB_PATH = "data/master/master.sqlite3"
# os.makedirs("data/master", exist_ok=True)

def init_master_db():
    conn = sqlite3.connect(MASTER_DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tenants (
            tenant_id TEXT PRIMARY KEY,
            tenant_name TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            position TEXT,
            date_of_joining DATE,
            dob DATE,
            tenant_id TEXT NOT NULL,
            FOREIGN KEY (tenant_id) REFERENCES tenants(tenant_id)
        )
    """)
    conn.commit()
    conn.close()

def add_tenant(tenant_id: str, tenant_name: str):
    conn = sqlite3.connect(MASTER_DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO tenants (tenant_id, tenant_name) VALUES (?, ?)",
        (tenant_id, tenant_name)
    )
    conn.commit()
    conn.close()
    # Create per-tenant folder
    tenant_folder = f"data/tenants/{tenant_id}"
    os.makedirs(os.path.join(tenant_folder, "documents"), exist_ok=True)

def add_user(name, email, password, tenant_id, position=None, doj=None, dob=None):
    password_hash = hashlib.sha256(password.encode()).hexdigest()
    conn = sqlite3.connect(MASTER_DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO users (name,email,password_hash,position,date_of_joining,dob,tenant_id)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (name, email, password_hash, position, doj, dob, tenant_id))
    conn.commit()
    conn.close()

# def authenticate_user(email, password):
#     password_hash = hashlib.sha256(password.encode()).hexdigest()
#     conn = sqlite3.connect(MASTER_DB_PATH)
#     cursor = conn.cursor()
#     cursor.execute("SELECT user_id, tenant_id FROM users WHERE email=? AND password_hash=?", (email, password_hash))
#     result = cursor.fetchone()
#     conn.close()
#     return result  # Returns (user_id, tenant_id) or None

# def authenticate_user(email, password):
#     password_hash = hashlib.sha256(password.encode()).hexdigest()
#     conn = sqlite3.connect(MASTER_DB_PATH)
#     cursor = conn.cursor()

#     cursor.execute("""
#         SELECT user_id, tenant_id, name 
#         FROM users 
#         WHERE email=? AND password_hash=?
#     """, (email, password_hash))

#     result = cursor.fetchone()
#     conn.close()
#     return result  # returns: (user_id, tenant_id, name)

import sqlite3, hashlib

def authenticate_user(email: str, password: str):
    email = (email or "").strip().lower()
    password = (password or "").strip()
    password_hash = hashlib.sha256(password.encode()).hexdigest()

    conn = sqlite3.connect(MASTER_DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT user_id, tenant_id, name
        FROM users
        WHERE LOWER(email)=? AND password_hash=?
    """, (email, password_hash))
    result = cursor.fetchone()
    conn.close()

    # result is either (id, tenant_id, name) or None
    return result



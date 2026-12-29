# backend/update_index_cron.py
import os
import sqlite3
import hashlib
from master_db import MASTER_DB_PATH
from tenant_manager import get_tenant_paths, load_faiss
from embeddings import EmbeddingModel
from utils import process_document

embedder = EmbeddingModel()

def file_hash(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            h.update(chunk)
    return h.hexdigest()

def ensure_tenant_db(paths):
    # create tenant sqlite and documents table if missing
    db_path = paths["db_path"]
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT UNIQUE,
            file_hash TEXT,
            chunks_count INTEGER,
            indexed_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()

def update_tenant_index(tenant_id: str):
    paths = get_tenant_paths(tenant_id)
    # ensure documents folder exists
    os.makedirs(paths["documents"], exist_ok=True)
    ensure_tenant_db(paths)

    faiss_db = load_faiss(tenant_id)  # will initialize empty if files missing
    doc_folder = paths["documents"]

    # read current files
    current_docs = {f for f in os.listdir(doc_folder) if f.lower().endswith(".pdf")}

    # read indexed docs from tenant sqlite
    conn = sqlite3.connect(paths["db_path"])
    cur = conn.cursor()
    cur.execute("SELECT filename, file_hash FROM documents")
    rows = cur.fetchall()
    indexed_info = {r[0]: r[1] for r in rows}
    conn.close()

    # detect removed docs (in index but not on disk)
    indexed_docs = set(indexed_info.keys())
    removed_docs = indexed_docs - current_docs

    # detect new docs (on disk but not indexed)
    new_docs = current_docs - indexed_docs

    # detect potentially modified docs (on disk and indexed but hash changed)
    modified_docs = set()
    for fname in current_docs & indexed_docs:
        path = os.path.join(doc_folder, fname)
        h = file_hash(path)
        if h != indexed_info.get(fname):
            modified_docs.add(fname)

    total_chunks_added = 0

    # remove deleted docs from FAISS and tenant DB
    if removed_docs:
        faiss_db.remove_documents(list(removed_docs))
        # delete from tenant sqlite db
        conn = sqlite3.connect(paths["db_path"])
        cur = conn.cursor()
        for fname in removed_docs:
            cur.execute("DELETE FROM documents WHERE filename=?", (fname,))
        conn.commit()
        conn.close()

    # re-index modified docs: remove old chunks and treat as new
    if modified_docs:
        faiss_db.remove_documents(list(modified_docs))
        # we'll re-add below as part of new/modified processing

    # process new + modified
    to_index = list(new_docs | modified_docs)
    for doc_name in to_index:
        path = os.path.join(doc_folder, doc_name)
        chunks = process_document(path)
        if not chunks:
            continue
        embeddings = embedder.embed_texts(chunks)
        faiss_db.add_embeddings(embeddings, chunks, doc_name=doc_name)
        total_chunks_added += len(chunks)
        # update tenant sqlite with hash + chunk count
        h = file_hash(path)
        conn = sqlite3.connect(paths["db_path"])
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO documents (filename, file_hash, chunks_count)
            VALUES (?, ?, ?)
            ON CONFLICT(filename) DO UPDATE SET file_hash=excluded.file_hash, chunks_count=excluded.chunks_count, indexed_at=CURRENT_TIMESTAMP
        """, (doc_name, h, len(chunks)))
        conn.commit()
        conn.close()

    faiss_db._save_index()
    print(f"[{tenant_id}] added {len(to_index)} files, removed {len(removed_docs)}, chunks_added={total_chunks_added}")
    return {"tenant_id": tenant_id, "added_files": list(to_index), "removed_files": list(removed_docs), "chunks_added": total_chunks_added}

def update_all_tenants():
    # iterate master db tenant list
    conn = sqlite3.connect(MASTER_DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT tenant_id FROM tenants")
    tenants = [v[0] for v in cursor.fetchall()]
    conn.close()

    results = []
    for tenant_id in tenants:
        try:
            res = update_tenant_index(tenant_id)
            results.append(res)
        except Exception as e:
            print(f"Error updating {tenant_id}: {e}")
    return results

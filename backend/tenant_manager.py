# backend/tenant_manager.py
import os
from faiss_index import LocalFAISS

BASE_tenant_PATH = "data/tenants"

def get_tenant_paths(tenant_id: str):
    base = os.path.join(BASE_tenant_PATH, tenant_id)
    return {
        "documents": os.path.join(base, "documents"),
        "faiss_path": os.path.join(base, "faiss.index"),
        "meta_path": os.path.join(base, "meta.pkl"),
        "db_path": os.path.join(base, "db.sqlite3")
    }

def load_faiss(tenant_id: str):
    paths = get_tenant_paths(tenant_id)
    # ensure folder exists
    os.makedirs(os.path.dirname(paths["documents"]) or ".", exist_ok=True)
    # LocalFAISS constructor already calls _load_index
    faiss_db = LocalFAISS(index_file=paths["faiss_path"], meta_file=paths["meta_path"])
    return faiss_db

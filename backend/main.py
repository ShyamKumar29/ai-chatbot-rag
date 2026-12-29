from datetime import datetime, timedelta
import os
import sqlite3
import requests
import shutil

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Form, File, UploadFile, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from google import genai
from jose import JWTError, jwt

from embeddings import EmbeddingModel
from llm_client import Phi2Client
from master_db import authenticate_user, init_master_db
from tenant_manager import get_tenant_paths, load_faiss
from update_index_cron import update_all_tenants, update_tenant_index


load_dotenv()


# --- App setup ---
app = FastAPI(title="📘 Multi-Tenant Chat API")


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # frontend origin can be restricted later
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Initialize master DB ---
init_master_db()

# --- Global instances ---
embedder = EmbeddingModel()
JWT_SECRET = os.getenv("JWT_SECRET", "supersecretkey")
JWT_ALGO = "HS256"
# phi_client = Phi2Client()
api_key = os.getenv("GOOGLE_API_KEY")
cse_id = os.getenv("GOOGLE_CSE_ID")


# ---------------- AUTH ---------------- #
@app.post("/login/")
async def login(email: str = Form(...), password: str = Form(...)):
    auth = authenticate_user(email, password)
    if not auth:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    _, tenant_id, user_name = auth

    token_data = {
        "sub": email,
        "tenant_id": tenant_id,
        "user_name": user_name,
        "exp": datetime.utcnow() + timedelta(hours=12),
    }

    token = jwt.encode(token_data, JWT_SECRET, algorithm=JWT_ALGO)

    return {
        "access_token": token,
        "tenant_id": tenant_id,
        "user_name": user_name,
    }


# Dependency to extract tenant_id from token
def get_tenant_from_token(authorization: str = Header(...)):
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid token format")

    token = authorization.split(" ")[1]
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGO])
        tenant_id = payload.get("tenant_id")
        if not tenant_id:
            raise HTTPException(status_code=401, detail="Invalid token payload")
        return tenant_id
    except JWTError:
        raise HTTPException(status_code=401, detail="Token expired or invalid")


# ---------------- UPDATE INDEX ---------------- #
@app.post("/update_index/")
def update_index():
    results = update_all_tenants()
    return {"message": "update_all_complete", "results": results}


# ---------------- DOCUMENTS MANAGEMENT ---------------- #
@app.get("/documents/")
def list_documents(tenant_id: str = Depends(get_tenant_from_token)):
    paths = get_tenant_paths(tenant_id)
    db_path = paths["db_path"]
    if not os.path.exists(db_path):
        return {"documents": []}
        
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='documents'")
    if not cur.fetchone():
        conn.close()
        return {"documents": []}
        
    cur.execute("SELECT filename, chunks_count, indexed_at FROM documents ORDER BY indexed_at DESC")
    docs = [{"filename": r[0], "chunks_count": r[1], "indexed_at": r[2]} for r in cur.fetchall()]
    conn.close()
    return {"documents": docs}

@app.post("/upload_document/")
def upload_document(file: UploadFile = File(...), tenant_id: str = Depends(get_tenant_from_token)):
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")
        
    paths = get_tenant_paths(tenant_id)
    doc_dir = paths["documents"]
    os.makedirs(doc_dir, exist_ok=True)
    
    file_path = os.path.join(doc_dir, file.filename)
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    # Trigger processing
    res = update_tenant_index(tenant_id)
    return {"message": "File uploaded and indexed successfully", "details": res}


# ---------------- ASK QUESTION ---------------- #
@app.post("/ask_question/")
async def ask_question(query: str = Form(...), tenant_id: str = Depends(get_tenant_from_token)):
    paths = get_tenant_paths(tenant_id)
    faiss_db = load_faiss(tenant_id)

    # Search FAISS
    query_emb = embedder.embed_texts([query])[0]
    results = faiss_db.search(
        query_text=query,
        query_embedding=query_emb,
        k=6,
        threshold=0.1,        # FAISS pre-filter lowered
        rerank=False,         # skip local rerank
    )

    if not results:
        return {"query": query, "answer": "No documents found", "sources": [], "websearch":perform_web_search(query)}

    combined_context = "\n".join(results)
    
    try:
        client = genai.Client(api_key=api_key)
        prompt = (
            "You are an AI assistant that answers questions using ONLY the provided document context.\n"
            "Rules to follow:\n"
            "1. Use only the context from the uploaded documents to answer the question.\n"
            "2. Do NOT make up any information.\n"
            "3. Keep answers concise, clear, and relevant.\n"
            f"CONTEXT:\n{combined_context}\n\n"
            f"QUESTION:\n{query}\n\n"
            "ANSWER:"
        )
        llm_resp = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
        )
        answer = llm_resp.text.strip()
    except Exception as e:
        print("LLM error:", e)
        answer = "Sorry! I found context but the LLM failed to generate a response."

    sources = [r[:80] + "..." for r in results]

    # Log query
    conn = sqlite3.connect(paths["db_path"])
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS queries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            query TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("INSERT INTO queries (query) VALUES (?)", (query,))
    conn.commit()
    conn.close()

    return {"query": query, "answer": answer, "sources": sources, "websearch":perform_web_search(query)}


# ---------------- WEB SEARCH ---------------- #
def perform_web_search(query, num_results=5):
    """
    Perform a Google Custom Search.

    Args:
        query (str): Search query string.
        api_key (str): Your Google API key.
        cse_id (str): Your Custom Search Engine ID.
        num_results (int): Number of results to fetch (max 10 per request).

    Returns:
        list of dict: Each dict contains 'title', 'link', and 'snippet'.
    """
    url = "https://www.googleapis.com/customsearch/v1"
    params = {
        "q": query,
        "key": api_key,
        "cx": cse_id,
        "num": num_results
    }

    response = requests.get(url, params=params)
    results = []

    if response.status_code == 200:
        data = response.json()
        for item in data.get("items", []):
            results.append({
                "title": item.get("title"),
                "link": item.get("link"),
                "snippet": item.get("snippet")
            })
    else:
        print(f"Error: {response.status_code} - {response.text}")

    return results
    

@app.get("/websearch/")
def web_search(q: str):
    return perform_web_search(q)

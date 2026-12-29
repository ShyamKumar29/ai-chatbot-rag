import os
from dotenv import load_dotenv
from tenant_manager import load_faiss
from embeddings import EmbeddingModel

load_dotenv()
embedder = EmbeddingModel()
faiss_db = load_faiss("tenant001")

query = "whats the manual about?"
query_emb = embedder.embed_texts([query])[0]
results = faiss_db.search(
    query_text=query,
    query_embedding=query_emb,
    k=5,
    threshold=0.2,
    rerank=False
)
print("RESULTS LEN:", len(results))
for r in results:
    print(r[:100])

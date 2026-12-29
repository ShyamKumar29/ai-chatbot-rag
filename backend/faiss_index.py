# backend/faiss_index.py
import faiss
import numpy as np
import os
import pickle
from rank_bm25 import BM25Okapi

class LocalFAISS:
    def __init__(self, dim=384, index_file="data/faiss.index", meta_file="data/meta.pkl",
                 use_cosine=True, rerank_model=None, hybrid=False, alpha=0.6):
        """
        dim: embedding dimension
        use_cosine: if True, normalize embeddings
        rerank_model: optional SentenceTransformer for LLM re-ranking
        hybrid: if True, enable Hybrid (FAISS + BM25) search
        alpha: FAISS weight in hybrid scoring (0–1)
        """
        self.dim = dim
        self.index_file = index_file
        self.meta_file = meta_file
        self.use_cosine = use_cosine
        self.rerank_model = rerank_model
        self.hybrid = hybrid
        self.alpha = alpha

        self.metadata = []
        self.index = self._init_index()
        self.bm25 = None  # Sparse retriever
        self._load_index()

    # -----------------------------
    # Init + Persistence
    # -----------------------------
    def _init_index(self):
        if self.use_cosine:
            return faiss.IndexFlatIP(self.dim)
        return faiss.IndexFlatL2(self.dim)

    def _load_index(self):
        if os.path.exists(self.index_file) and os.path.exists(self.meta_file):
            try:
                self.index = faiss.read_index(self.index_file)
            except Exception:
                self.index = self._init_index()
            try:
                with open(self.meta_file, "rb") as f:
                    self.metadata = pickle.load(f)
            except Exception:
                self.metadata = []
        else:
            self.index = self._init_index()
            self.metadata = []

        # Initialize BM25 if hybrid
        if self.hybrid and self.metadata:
            texts = [m["text"].lower().split() for m in self.metadata]
            self.bm25 = BM25Okapi(texts)

    def _save_index(self):
        os.makedirs(os.path.dirname(self.index_file) or ".", exist_ok=True)
        faiss.write_index(self.index, self.index_file)
        with open(self.meta_file, "wb") as f:
            pickle.dump(self.metadata, f)

    # -----------------------------
    # Add Embeddings
    # -----------------------------
    def add_embeddings(self, embeddings, texts, doc_name=None):
        embeddings = np.array(embeddings, dtype=np.float32)
        if embeddings.ndim == 1:
            embeddings = embeddings.reshape(1, -1)
        elif embeddings.ndim > 2:
            embeddings = embeddings.reshape(len(embeddings), -1)

        if embeddings.shape[1] != self.dim:
            raise ValueError(f"Embedding dimension mismatch: expected {self.dim}, got {embeddings.shape[1]}")

        if self.use_cosine:
            faiss.normalize_L2(embeddings)

        self.index.add(embeddings)

        if isinstance(texts, str):
            texts = [texts]

        for i, item in enumerate(texts):
            if isinstance(item, dict):
                self.metadata.append({
                    "doc_name": doc_name,
                    "section": item.get("section", "General"),
                    "text": item.get("text", ""),
                    "embedding": embeddings[i].tolist()
                })
            else:
                self.metadata.append({
                    "doc_name": doc_name,
                    "section": "General",
                    "text": item,
                    "embedding": embeddings[i].tolist()
                })

        # Rebuild BM25 index if hybrid mode is on
        if self.hybrid:
            tokenized_texts = [m["text"].lower().split() for m in self.metadata]
            self.bm25 = BM25Okapi(tokenized_texts)

        self._save_index()

    # -----------------------------
    # Hybrid Search
    # -----------------------------
    def search(self, query_text, query_embedding, k=5, threshold=0.65,
           rerank=True, rerank_threshold=0.6, bm25_top_n=50):

        if self.index.ntotal == 0:
            return []

        # Normalize query vector
        query_vec = np.array([query_embedding], dtype=np.float32)
        if self.use_cosine:
            faiss.normalize_L2(query_vec)

        # ------------------------------------------
        # 1. BM25 PRE-FILTER (HYBRID MODE)
        # ------------------------------------------
        if self.hybrid and self.bm25:
            tokenized_query = query_text.lower().split()
            bm25_scores = self.bm25.get_scores(tokenized_query)

            # Select top-N sparse candidates
            top_indices = np.argsort(bm25_scores)[-bm25_top_n:]

            # Extract embeddings for these candidates
            top_embeddings = np.array(
                [self.metadata[i]['embedding'] for i in top_indices],
                dtype=np.float32
            )

            if self.use_cosine:
                faiss.normalize_L2(top_embeddings)

            # TEMPORARY LOCAL FAISS INDEX
            tmp_index = faiss.IndexFlatIP(self.dim)
            tmp_index.add(top_embeddings)

            # Dense similarity among sparse candidates
            dense_scores, dense_idx = tmp_index.search(query_vec, bm25_top_n)

            # Map to global indices
            dense_map = {}
            for local_rnk, local_idx in enumerate(dense_idx[0]):
                global_idx = top_indices[local_idx]
                dense_map[global_idx] = float(dense_scores[0][local_rnk])

            # Normalize BM25 scores safely
            bm25_min, bm25_max = np.min(bm25_scores), np.max(bm25_scores)
            if bm25_max == bm25_min:
                bm25_norm = np.ones_like(bm25_scores)
            else:
                bm25_norm = (bm25_scores - bm25_min) / (bm25_max - bm25_min + 1e-8)

            # Combine sparse + dense = HYBRID
            hybrid_scores = {}
            for idx in top_indices:
                dense_s = dense_map.get(idx, 0)
                sparse_s = bm25_norm[idx]
                hybrid_scores[idx] = self.alpha * dense_s + (1 - self.alpha) * sparse_s

            # Sort top-K
            ranked = sorted(hybrid_scores.items(), key=lambda x: x[1], reverse=True)[:k]
            candidates = [{"text": self.metadata[i]["text"], "score": s} for i, s in ranked]

        else:
            # ------------------------------------------
            # PURE FAISS SEARCH (NO BM25)
            # ------------------------------------------
            distances, faiss_idx = self.index.search(query_vec, k)

            candidates = []
            for i, idx in enumerate(faiss_idx[0]):
                if 0 <= idx < len(self.metadata):
                    score = distances[0][i] if self.use_cosine else 1 / (1 + distances[0][i])
                    if score >= threshold:
                        candidates.append({"text": self.metadata[idx]["text"], "score": float(score)})

        # ------------------------------------------
        # 2. REMOVE DUPLICATES
        # ------------------------------------------
        seen = set()
        unique = []
        for c in candidates:
            if c["text"] not in seen:
                unique.append(c)
                seen.add(c["text"])
        candidates = unique

        # ------------------------------------------
        # 3. OPTIONAL RE-RANK
        # ------------------------------------------
        if rerank and self.rerank_model and len(candidates) > 1:
            import torch
            texts = [c["text"] for c in candidates]

            rerank_emb = self.rerank_model.encode([query_text] + texts, convert_to_tensor=True)
            q_emb, t_embs = rerank_emb[0], rerank_emb[1:]

            sims = torch.nn.functional.cosine_similarity(q_emb, t_embs)
            reranked = [
                {"text": texts[i], "score": sims[i].item()}
                for i in range(len(texts))
                if sims[i].item() >= rerank_threshold
            ]
            candidates = sorted(reranked, key=lambda x: x["score"], reverse=True)

        return [c["text"] for c in candidates]

    def remove_documents(self, doc_names):
        """
        Remove all chunks belonging to documents in doc_names and rebuild
        FAISS + metadata + BM25 (if hybrid).
        """

        # Accept string or list
        if isinstance(doc_names, str):
            doc_names = [doc_names]

        # Filter metadata
        new_metadata = [m for m in self.metadata if m.get("doc_name") not in doc_names]

        # If nothing left → reset everything
        if not new_metadata:
            self.metadata = []
            self.index = self._init_index()
            self.bm25 = None
            self._save_index()
            return

        # Extract embeddings
        all_embeddings = np.array([m["embedding"] for m in new_metadata], dtype=np.float32)

        # Normalize if using cosine
        if self.use_cosine:
            faiss.normalize_L2(all_embeddings)

        # Rebuild FAISS index
        self.index = self._init_index()
        self.index.add(all_embeddings)

        # Update metadata list
        self.metadata = new_metadata

        # Rebuild BM25 (if hybrid mode is active)
        if self.hybrid:
            tokenized = [m["text"].lower().split() for m in self.metadata]
            self.bm25 = BM25Okapi(tokenized)

        # Save updated files
        self._save_index()





# rag_retrieval.py
from pymongo import MongoClient
from sentence_transformers import SentenceTransformer
import numpy as np
from typing import List, Dict

# Config - change as needed
MONGO_URI = "mongodb://localhost:27017"
DB_NAME = "rag_db"
COLLECTION = "documents"
EMBED_MODEL = "all-MiniLM-L6-v2"  # must match ingestion model

# Connect once (module import) - safe for simple apps
_client = MongoClient(MONGO_URI)
_db = _client[DB_NAME]
_coll = _db[COLLECTION]

# Load embedding model once
_model = SentenceTransformer(EMBED_MODEL)

def _normalize(vec: np.ndarray) -> np.ndarray:
    denom = np.linalg.norm(vec)
    return vec / (denom + 1e-12)

def retrieve_context(query: str, k: int = 3) -> List[Dict]:
    """
    Returns top-k documents (dicts with 'text' and 'metadata') most similar to query.
    - Uses the same embedding model as ingestion.
    - Performs in-Python cosine similarity (suitable for small/medium collections).
    """
    if not query or _coll.count_documents({}) == 0:
        return []

    # 1) embed query
    q_emb = _model.encode([query], convert_to_numpy=True)[0]
    q_emb = _normalize(q_emb)

    # 2) load candidate embeddings from MongoDB (only necessary fields)
    # For medium collections you can load all embeddings; for large do ANN search instead.
    cursor = _coll.find({}, {"text": 1, "metadata": 1, "embedding": 1})
    docs = []
    embeddings = []
    for d in cursor:
        emb = d.get("embedding")
        if not emb:
            continue
        docs.append(d)
        embeddings.append(np.array(emb, dtype=float))

    if not embeddings:
        return []

    mat = np.vstack(embeddings)  # shape (N, dim)
    # normalize matrix rows for cosine
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    mat_norm = mat / (norms + 1e-12)

    # 3) compute cosine similarities quickly (dot product with normalized vectors)
    scores = mat_norm.dot(q_emb)

    # 4) pick top-k indices
    top_idx = np.argsort(scores)[::-1][:k]
    results = []
    for i in top_idx:
        d = docs[int(i)]
        results.append({
            "score": float(scores[int(i)]),
            "text": d.get("text"),
            "metadata": d.get("metadata"),
        })
    return results

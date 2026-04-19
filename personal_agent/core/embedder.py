"""
Embedding engine — converts text to semantic vectors.

Uses sentence-transformers with the all-MiniLM-L6-v2 model:
  - 384-dimensional vectors
  - Runs fully on CPU (no GPU needed)
  - Downloads once (~80MB), then cached locally
  - Fast: ~5ms per embedding on a MacBook

Why this model: it's specifically trained for semantic similarity,
meaning texts with similar *meaning* produce similar vectors even
when they share no common words. That's exactly what we need for
memory retrieval.
"""

import numpy as np
from sentence_transformers import SentenceTransformer

# Load once at module level — expensive to reload each time
# First run downloads the model to ~/.cache/huggingface/
_model = None


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        print("[Embedder] Loading embedding model (first run may take 30s)...")
        _model = SentenceTransformer("all-MiniLM-L6-v2")
        print("[Embedder] Model ready.")
    return _model


def embed(text: str) -> list[float]:
    """Convert text to a 384-dimensional embedding vector."""
    model = _get_model()
    vector = model.encode(text, convert_to_numpy=True)
    return vector.tolist()


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """
    Measure how similar two vectors are.
    Returns 1.0 for identical meaning, 0.0 for completely unrelated.
    The math: cos(angle between vectors) = dot product / (magnitude_a * magnitude_b)
    """
    va = np.array(a)
    vb = np.array(b)
    # Avoid division by zero if either vector is all zeros
    norm_a = np.linalg.norm(va)
    norm_b = np.linalg.norm(vb)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(np.dot(va, vb) / (norm_a * norm_b))


def find_similar(query_text: str, stored_embeddings: list[dict], top_k: int = 5) -> list[dict]:
    """
    Find the top-k most semantically similar stored memories to the query.

    stored_embeddings is a list of dicts with at minimum:
      {"id": int, "vector": list[float], "user_msg": str, "summary": str}

    Returns the same dicts sorted by similarity, highest first, with
    a "similarity" score added to each.
    """
    if not stored_embeddings:
        return []

    query_vector = embed(query_text)

    scored = []
    for item in stored_embeddings:
        score = cosine_similarity(query_vector, item["vector"])
        scored.append({**item, "similarity": score})

    # Sort by similarity descending, return top k
    scored.sort(key=lambda x: x["similarity"], reverse=True)
    return scored[:top_k]

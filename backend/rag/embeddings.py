"""
Embedding service using Sentence Transformers.
Generates normalized vectors for both documents and queries.
"""
import os
import numpy as np
from backend.utils.logger import get_logger

logger = get_logger(__name__)

_model = None
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")


def init_embeddings():
    """Load the embedding model. Called once at app startup."""
    global _model
    try:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(EMBEDDING_MODEL)
        logger.info(f"Embedding model loaded: {EMBEDDING_MODEL}")
    except Exception as e:
        logger.error(f"Embedding model load failed: {e}")
        raise


def embed_texts(texts: list[str]) -> np.ndarray:
    """
    Embed a list of texts.
    Returns a float32 numpy array of shape (len(texts), embedding_dim).
    """
    if _model is None:
        raise RuntimeError("Embedding model not initialized. Call init_embeddings() first.")
    if not texts:
        raise ValueError("Cannot embed empty text list.")
    try:
        embeddings = _model.encode(texts, convert_to_numpy=True, normalize_embeddings=True)
        return embeddings.astype(np.float32)
    except Exception as e:
        logger.error(f"Embedding generation failed: {e}")
        raise RuntimeError(f"Embedding failed: {e}")


def embed_query(query: str) -> np.ndarray:
    """Embed a single query string. Returns shape (1, dim)."""
    return embed_texts([query])


def get_embedding_dim() -> int:
    """Return the embedding dimension of the loaded model."""
    if _model is None:
        raise RuntimeError("Embedding model not initialized.")
    return _model.get_sentence_embedding_dimension()

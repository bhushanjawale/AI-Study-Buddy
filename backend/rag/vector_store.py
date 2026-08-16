"""
FAISS vector store with user-level isolation.
Stores embeddings in FAISS and metadata in a parallel JSON file.
"""
import os
import json
import pickle
import numpy as np
from pathlib import Path
from backend.utils.logger import get_logger

logger = get_logger(__name__)

VECTOR_DB_PATH = Path(os.getenv("VECTOR_DB_PATH", "data/indexes"))
INDEX_FILE = VECTOR_DB_PATH / "faiss.index"
META_FILE = VECTOR_DB_PATH / "metadata.pkl"

# In-memory state
_index = None          # faiss.IndexFlatIP
_metadata: list[dict] = []   # parallel list to FAISS vectors


def init_vector_store():
    """Load existing FAISS index from disk, or create a new one."""
    global _index, _metadata
    VECTOR_DB_PATH.mkdir(parents=True, exist_ok=True)

    if INDEX_FILE.exists() and META_FILE.exists():
        try:
            import faiss
            _index = faiss.read_index(str(INDEX_FILE))
            with open(META_FILE, "rb") as f:
                _metadata = pickle.load(f)
            logger.info(f"FAISS index loaded: {_index.ntotal} vectors.")
            return
        except Exception as e:
            logger.warning(f"Could not load existing index ({e}). Creating fresh index.")

    _create_new_index()


def _create_new_index():
    global _index, _metadata
    from backend.rag.embeddings import get_embedding_dim
    import faiss
    dim = get_embedding_dim()
    _index = faiss.IndexFlatIP(dim)  # Inner product on normalized vectors = cosine similarity
    _metadata = []
    logger.info(f"New FAISS index created (dim={dim}).")


def add_chunks(chunks: list[dict], embeddings: np.ndarray) -> None:
    """
    Add chunk embeddings and their metadata to the store.

    Args:
        chunks: list of chunk metadata dicts (must include chunk_id, user_id, etc.)
        embeddings: float32 numpy array shape (len(chunks), dim)
    """
    global _index, _metadata
    if _index is None:
        raise RuntimeError("Vector store not initialized.")
    if len(chunks) != len(embeddings):
        raise ValueError("chunks and embeddings must have the same length.")

    _index.add(embeddings)
    _metadata.extend(chunks)
    _save()
    logger.info(f"Added {len(chunks)} chunks. Total: {_index.ntotal}")


def search(query_embedding: np.ndarray, user_id: str, top_k: int = 5) -> list[dict]:
    """
    Search for the top-K most similar chunks owned by user_id.

    Returns list of chunk dicts with an added 'score' field.
    """
    if _index is None or _index.ntotal == 0:
        return []

    # Search more candidates to account for user filtering
    search_k = min(top_k * 10, _index.ntotal)
    scores, indices = _index.search(query_embedding, search_k)

    results = []
    for score, idx in zip(scores[0], indices[0]):
        if idx < 0 or idx >= len(_metadata):
            continue
        meta = _metadata[idx]
        if meta.get("user_id") != user_id:
            continue  # strict user isolation
        results.append({**meta, "score": float(score)})
        if len(results) >= top_k:
            break

    return results


def delete_document_chunks(document_id: str, user_id: str) -> None:
    """
    Remove all chunks for a document from the store.
    FAISS IndexFlatIP doesn't support deletion, so we rebuild the index.
    """
    global _index, _metadata
    if _index is None:
        return

    keep_indices = [
        i for i, m in enumerate(_metadata)
        if not (m.get("document_id") == document_id and m.get("user_id") == user_id)
    ]

    if len(keep_indices) == len(_metadata):
        return  # nothing to delete

    import faiss
    from backend.rag.embeddings import get_embedding_dim

    if not keep_indices:
        _create_new_index()
        _save()
        return

    # Reconstruct index with remaining vectors
    dim = get_embedding_dim()
    all_vectors = np.zeros((len(keep_indices), dim), dtype=np.float32)
    for new_i, old_i in enumerate(keep_indices):
        _index.reconstruct(old_i, all_vectors[new_i])

    new_index = faiss.IndexFlatIP(dim)
    new_index.add(all_vectors)
    _index = new_index
    _metadata = [_metadata[i] for i in keep_indices]
    _save()
    logger.info(f"Deleted chunks for document {document_id}. Remaining: {_index.ntotal}")


def get_document_chunk_count(document_id: str) -> int:
    return sum(1 for m in _metadata if m.get("document_id") == document_id)


def _save():
    """Persist FAISS index and metadata to disk."""
    import faiss
    faiss.write_index(_index, str(INDEX_FILE))
    with open(META_FILE, "wb") as f:
        pickle.dump(_metadata, f)

"""
RAG Retriever — converts a query to embedding, searches FAISS,
filters by user, deduplicates, and returns ranked chunks.
"""
import os
from backend.rag.embeddings import embed_query
from backend.rag.vector_store import search
from backend.utils.logger import get_logger

logger = get_logger(__name__)

TOP_K = int(os.getenv("TOP_K_RETRIEVAL", 5))
MIN_SCORE = 0.25  # minimum cosine similarity to consider relevant


def retrieve(query: str, user_id: str, top_k: int = TOP_K) -> list[dict]:
    """
    Retrieve the most relevant chunks for a query, scoped to user_id.

    Pipeline:
      1. Embed query
      2. FAISS similarity search
      3. Filter by user_id (enforced in vector_store.search)
      4. Filter by minimum relevance score
      5. Deduplicate by chunk_id
      6. Return top_k results

    Returns:
        list of dicts: {text, filename, page, score, chunk_id, document_id}
    """
    if not query.strip():
        return []

    try:
        query_vec = embed_query(query)
        candidates = search(query_vec, user_id, top_k=top_k * 2)
    except Exception as e:
        logger.error(f"Retrieval error for user {user_id}: {e}")
        return []

    # Filter low-confidence results
    candidates = [c for c in candidates if c.get("score", 0) >= MIN_SCORE]

    # Deduplicate by chunk_id
    seen = set()
    unique = []
    for c in candidates:
        cid = c.get("chunk_id")
        if cid not in seen:
            seen.add(cid)
            unique.append(c)

    results = unique[:top_k]
    logger.info(
        f"Retrieved {len(results)} chunks for user={user_id}, "
        f"query='{query[:60]}...'"
    )
    return results


def has_relevant_context(chunks: list[dict], threshold: float = MIN_SCORE) -> bool:
    """Return True if at least one chunk meets the relevance threshold."""
    return any(c.get("score", 0) >= threshold for c in chunks)

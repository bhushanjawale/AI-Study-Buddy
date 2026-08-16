"""
RAG Pipeline — orchestrates:
  Document ingestion: load → clean → chunk → embed → index
  Query answering:    retrieve → build context → prompt → LLM → cite sources
"""
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from backend.rag.loaders.pdf_loader import load_pdf
from backend.rag.loaders.txt_loader import load_txt
from backend.rag.loaders.docx_loader import load_docx
from backend.rag.loaders.pptx_loader import load_pptx
from backend.rag.chunker import chunk_pages
from backend.rag.embeddings import embed_texts
from backend.rag.vector_store import add_chunks, delete_document_chunks
from backend.rag.retriever import retrieve, has_relevant_context
from backend.ai.llm_service import generate_text
from backend.ai.prompt_templates import build_rag_prompt
from backend.ai.fallbacks import answer_from_chunks
from backend.database import firebase
from backend.utils.logger import get_logger

logger = get_logger(__name__)

LOADERS = {
    "pdf": load_pdf,
    "txt": load_txt,
    "docx": load_docx,
    "pptx": load_pptx,
}


# ── Document Ingestion ────────────────────────────────────────────────────────

def ingest_document(file_path: str, filename: str, user_id: str,
                    subject: str = "") -> dict:
    """
    Full ingestion pipeline for an uploaded document.

    Returns document metadata dict.
    Raises RuntimeError on failure.
    """
    ext = Path(filename).suffix.lstrip(".").lower()
    if ext not in LOADERS:
        raise ValueError(f"Unsupported file type: .{ext}")

    document_id = str(uuid.uuid4())
    doc_meta = {
        "document_id": document_id,
        "uid": user_id,
        "filename": filename,
        "file_type": ext,
        "subject": subject,
        "upload_date": datetime.now(timezone.utc).isoformat(),
        "processing_status": "processing",
    }

    try:
        firebase.save_document_meta(doc_meta)
        firebase.update_document_status(document_id, "processing")

        # 1. Load
        loader = LOADERS[ext]
        pages = loader(file_path)
        logger.info(f"Loaded {len(pages)} pages from '{filename}'")

        # 2. Chunk
        chunks = chunk_pages(pages, document_id, user_id, filename)
        logger.info(f"Created {len(chunks)} chunks from '{filename}'")

        # 3. Embed
        texts = [c["text"] for c in chunks]
        embeddings = embed_texts(texts)
        logger.info(f"Generated {len(embeddings)} embeddings for '{filename}'")

        # 4. Index
        add_chunks(chunks, embeddings)
        logger.info(f"Indexed '{filename}' into FAISS")

        # 5. Update status
        doc_meta["processing_status"] = "ready"
        doc_meta["chunk_count"] = len(chunks)
        firebase.save_document_meta(doc_meta)

        return doc_meta

    except Exception as e:
        logger.error(f"Ingestion failed for '{filename}': {e}")
        firebase.update_document_status(document_id, "failed")
        raise RuntimeError(f"Document processing failed: {e}")


def delete_document(document_id: str, user_id: str) -> None:
    """Remove document from FAISS index and Firestore."""
    delete_document_chunks(document_id, user_id)
    firebase.delete_document(document_id)
    logger.info(f"Deleted document {document_id} for user {user_id}")


# ── Query Answering ───────────────────────────────────────────────────────────

def answer_question(question: str, user_id: str, mode: str = "normal") -> dict:
    """
    Full RAG query pipeline.

    Returns:
        {
            "answer": str,
            "sources": [{"filename": str, "page": int, "score": float}],
            "has_context": bool
        }
    """
    # 1. Retrieve relevant chunks
    chunks = retrieve(question, user_id)

    if not chunks or not has_relevant_context(chunks):
        return {
            "answer": (
                "I couldn't find enough relevant information in your uploaded study material. "
                "Try asking the question differently or upload additional notes."
            ),
            "sources": [],
            "has_context": False,
        }

    # 2. Build prompt with context
    prompt = build_rag_prompt(question, chunks, mode)

    # 3. Generate answer
    try:
        answer = generate_text(prompt, temperature=0.3)
    except Exception as e:
        logger.warning(f"LLM unavailable; returning note-grounded answer: {e}")
        answer = answer_from_chunks(question, chunks, mode)

    # 4. Format sources (deduplicated)
    sources = _deduplicate_sources(chunks)

    return {
        "answer": answer,
        "sources": sources,
        "has_context": True,
    }


def get_context_for_topic(topic: str, user_id: str, top_k: int = 8) -> list[dict]:
    """Retrieve context chunks for a topic — used by quiz/flashcard/summary generators."""
    return retrieve(topic, user_id, top_k=top_k)


def build_context_text(chunks: list[dict]) -> str:
    """Concatenate chunk texts into a single context string."""
    return "\n\n".join(c["text"] for c in chunks)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _deduplicate_sources(chunks: list[dict]) -> list[dict]:
    seen = set()
    sources = []
    for c in chunks:
        key = (c.get("filename"), c.get("page"))
        if key not in seen:
            seen.add(key)
            sources.append({
                "filename": c.get("filename", "Unknown"),
                "page": c.get("page"),
                "score": round(c.get("score", 0), 3),
            })
    return sources

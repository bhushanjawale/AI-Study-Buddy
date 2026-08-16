"""
Text chunker — splits extracted pages into overlapping chunks
with preference for sentence/paragraph boundaries.
"""
import os
import re
from backend.utils.logger import get_logger

logger = get_logger(__name__)

CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", 600))       # target tokens (~chars/4)
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", 75))  # overlap tokens


def chunk_pages(pages: list[dict], document_id: str, user_id: str,
                filename: str) -> list[dict]:
    """
    Convert extracted pages into overlapping text chunks with metadata.

    Args:
        pages: list of {"page": int, "text": str} from a loader
        document_id: unique document identifier
        user_id: owner's user ID
        filename: original filename

    Returns:
        list of chunk dicts with full metadata
    """
    all_chunks = []
    chunk_index = 0

    for page_data in pages:
        page_num = page_data["page"]
        text = _clean_text(page_data["text"])
        sentences = _split_sentences(text)
        page_chunks = _build_chunks(sentences)

        for chunk_text in page_chunks:
            if not chunk_text.strip():
                continue
            all_chunks.append({
                "chunk_id": f"{document_id}_chunk_{chunk_index}",
                "document_id": document_id,
                "user_id": user_id,
                "filename": filename,
                "page": page_num,
                "text": chunk_text.strip(),
            })
            chunk_index += 1

    logger.info(f"Chunked '{filename}': {len(pages)} pages → {len(all_chunks)} chunks.")
    return all_chunks


def _clean_text(text: str) -> str:
    """Remove excessive whitespace and non-printable characters."""
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[^\x20-\x7E\n]", " ", text)
    return text.strip()


def _split_sentences(text: str) -> list[str]:
    """Split text into sentences using punctuation boundaries."""
    # Split on sentence-ending punctuation followed by space/newline
    parts = re.split(r"(?<=[.!?])\s+", text)
    # Also split on newlines (paragraph breaks)
    sentences = []
    for part in parts:
        sentences.extend(part.split("\n"))
    return [s.strip() for s in sentences if s.strip()]


def _build_chunks(sentences: list[str]) -> list[str]:
    """
    Greedily build chunks up to CHUNK_SIZE tokens with CHUNK_OVERLAP.
    Token approximation: 1 token ≈ 4 characters.
    """
    char_limit = CHUNK_SIZE * 4
    overlap_chars = CHUNK_OVERLAP * 4

    chunks = []
    current = []
    current_len = 0

    for sentence in sentences:
        s_len = len(sentence)
        if current_len + s_len > char_limit and current:
            chunks.append(" ".join(current))
            # Keep overlap: walk back until we have ~overlap_chars
            overlap = []
            overlap_len = 0
            for sent in reversed(current):
                if overlap_len + len(sent) > overlap_chars:
                    break
                overlap.insert(0, sent)
                overlap_len += len(sent)
            current = overlap
            current_len = overlap_len

        current.append(sentence)
        current_len += s_len

    if current:
        chunks.append(" ".join(current))

    return chunks

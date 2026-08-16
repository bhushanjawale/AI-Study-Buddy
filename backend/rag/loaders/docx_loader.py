"""DOCX text extraction using python-docx."""
from backend.utils.logger import get_logger

logger = get_logger(__name__)


def load_docx(file_path: str) -> list[dict]:
    """
    Extract text from a DOCX file paragraph by paragraph.
    Groups paragraphs into logical 'pages' of ~50 paragraphs each.
    Returns list of dicts: {"page": int, "text": str}
    """
    try:
        from docx import Document
        doc = Document(file_path)
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]

        if not paragraphs:
            raise ValueError("DOCX file contains no readable text.")

        # Group into pseudo-pages of 50 paragraphs
        page_size = 50
        pages = []
        for i in range(0, len(paragraphs), page_size):
            chunk_text = "\n".join(paragraphs[i:i + page_size])
            pages.append({"page": (i // page_size) + 1, "text": chunk_text})

        logger.info(f"DOCX loaded: {file_path} — {len(paragraphs)} paragraphs, {len(pages)} sections.")
        return pages
    except Exception as e:
        logger.error(f"DOCX load error ({file_path}): {e}")
        raise RuntimeError(f"Failed to extract DOCX: {e}")

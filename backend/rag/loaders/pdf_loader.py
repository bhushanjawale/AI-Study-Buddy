"""PDF text extraction using PyMuPDF (fitz)."""
from backend.utils.logger import get_logger

logger = get_logger(__name__)


def load_pdf(file_path: str) -> list[dict]:
    """
    Extract text from a PDF file.
    Returns a list of page dicts: {"page": int, "text": str}
    """
    try:
        import pymupdf as fitz  # PyMuPDF
        pages = []
        with fitz.open(file_path) as doc:
            for page_num, page in enumerate(doc, start=1):
                text = page.get_text("text").strip()
                if text:
                    pages.append({"page": page_num, "text": text})
        logger.info(f"PDF loaded: {file_path} — {len(pages)} pages with text.")
        return pages
    except Exception as e:
        logger.error(f"PDF load error ({file_path}): {e}")
        raise RuntimeError(f"Failed to extract PDF: {e}")

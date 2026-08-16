"""Plain text file loader."""
from backend.utils.logger import get_logger

logger = get_logger(__name__)


def load_txt(file_path: str) -> list[dict]:
    """
    Load a plain text file.
    Returns a single-page dict list for consistency with other loaders.
    """
    try:
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            text = f.read().strip()
        if not text:
            raise ValueError("Text file is empty.")
        logger.info(f"TXT loaded: {file_path} — {len(text)} characters.")
        return [{"page": 1, "text": text}]
    except Exception as e:
        logger.error(f"TXT load error ({file_path}): {e}")
        raise RuntimeError(f"Failed to load TXT: {e}")

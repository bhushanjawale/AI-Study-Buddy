"""PPTX text extraction using python-pptx."""
from backend.utils.logger import get_logger

logger = get_logger(__name__)


def load_pptx(file_path: str) -> list[dict]:
    """
    Extract text from a PPTX file slide by slide.
    Returns list of dicts: {"page": int (slide number), "text": str}
    """
    try:
        from pptx import Presentation
        prs = Presentation(file_path)
        slides = []

        for slide_num, slide in enumerate(prs.slides, start=1):
            texts = []
            for shape in slide.shapes:
                if shape.has_text_frame:
                    for para in shape.text_frame.paragraphs:
                        line = para.text.strip()
                        if line:
                            texts.append(line)
            if texts:
                slides.append({"page": slide_num, "text": "\n".join(texts)})

        if not slides:
            raise ValueError("PPTX file contains no readable text.")

        logger.info(f"PPTX loaded: {file_path} — {len(slides)} slides with text.")
        return slides
    except Exception as e:
        logger.error(f"PPTX load error ({file_path}): {e}")
        raise RuntimeError(f"Failed to extract PPTX: {e}")

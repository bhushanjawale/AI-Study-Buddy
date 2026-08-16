import os
import re
from werkzeug.utils import secure_filename

ALLOWED_EXTENSIONS = {"pdf", "txt", "docx", "pptx"}
MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", 20))
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def safe_filename(filename: str) -> str:
    return secure_filename(filename)


def validate_upload(file) -> tuple[bool, str]:
    """Validate an uploaded file object. Returns (ok, error_message)."""
    if not file or file.filename == "":
        return False, "No file selected."

    if not allowed_file(file.filename):
        return False, f"Unsupported file type. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"

    # Check size by reading content length if available
    file.seek(0, 2)  # seek to end
    size = file.tell()
    file.seek(0)  # reset

    if size > MAX_FILE_SIZE_BYTES:
        return False, f"File too large. Maximum size is {MAX_FILE_SIZE_MB} MB."

    if size == 0:
        return False, "Uploaded file is empty."

    return True, ""


def validate_query(query: str) -> tuple[bool, str]:
    if not query or not query.strip():
        return False, "Query cannot be empty."
    if len(query.strip()) < 3:
        return False, "Query is too short."
    if len(query) > 2000:
        return False, "Query is too long (max 2000 characters)."
    return True, ""

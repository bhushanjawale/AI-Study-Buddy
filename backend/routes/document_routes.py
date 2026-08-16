"""Document management routes — upload, list, delete."""
import os
import uuid
from pathlib import Path
from flask import Blueprint, request, jsonify
from backend.rag.rag_pipeline import ingest_document, delete_document
from backend.database import firebase
from backend.utils.validators import validate_upload, safe_filename
from backend.routes.auth_middleware import require_auth
from backend.utils.logger import get_logger

doc_bp = Blueprint("documents", __name__)
logger = get_logger(__name__)

UPLOAD_FOLDER = Path(os.getenv("UPLOAD_FOLDER", "data/uploads"))


@doc_bp.route("", methods=["POST"])
@require_auth
def upload_document(uid: str):
    if "file" not in request.files:
        return jsonify({"success": False, "error": "No file provided."}), 400

    file = request.files["file"]
    subject = request.form.get("subject", "").strip()

    ok, err = validate_upload(file)
    if not ok:
        return jsonify({"success": False, "error": err}), 400

    # Save file with unique name
    original_name = safe_filename(file.filename)
    ext = original_name.rsplit(".", 1)[-1].lower()
    unique_name = f"{uuid.uuid4().hex}.{ext}"
    user_upload_dir = UPLOAD_FOLDER / uid
    user_upload_dir.mkdir(parents=True, exist_ok=True)
    file_path = user_upload_dir / unique_name
    file.save(str(file_path))

    try:
        doc_meta = ingest_document(str(file_path), original_name, uid, subject)
        return jsonify({"success": True, "document": doc_meta}), 201
    except Exception as e:
        # Clean up saved file on failure
        file_path.unlink(missing_ok=True)
        logger.error(f"Upload failed for user {uid}: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@doc_bp.route("", methods=["GET"])
@require_auth
def list_documents(uid: str):
    try:
        docs = firebase.get_user_documents(uid)
        return jsonify({"success": True, "documents": docs})
    except Exception as e:
        logger.error(f"List documents error: {e}")
        return jsonify({"success": False, "error": "Failed to retrieve documents."}), 500


@doc_bp.route("/<document_id>", methods=["DELETE"])
@require_auth
def remove_document(uid: str, document_id: str):
    try:
        doc = firebase.get_document(document_id)
        if not doc:
            return jsonify({"success": False, "error": "Document not found."}), 404
        if doc.get("uid") != uid:
            return jsonify({"success": False, "error": "Access denied."}), 403

        delete_document(document_id, uid)
        return jsonify({"success": True})
    except Exception as e:
        logger.error(f"Delete document error: {e}")
        return jsonify({"success": False, "error": "Failed to delete document."}), 500

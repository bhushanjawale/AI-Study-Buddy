"""Flashcard generation and retrieval routes."""
from flask import Blueprint, request, jsonify
from backend.flashcards.flashcard_generator import generate_flashcards
from backend.database import firebase
from backend.routes.auth_middleware import require_auth
from backend.utils.logger import get_logger

flashcard_bp = Blueprint("flashcards", __name__)
logger = get_logger(__name__)


@flashcard_bp.route("", methods=["POST"])
@require_auth
def create_flashcards(uid: str):
    data = request.get_json(silent=True) or {}
    topic = (data.get("topic") or "").strip()
    try:
        num_cards = int(data.get("num_cards", 10))
    except (TypeError, ValueError):
        return jsonify({"success": False, "error": "num_cards must be a number."}), 400

    if not topic:
        return jsonify({"success": False, "error": "Topic is required."}), 400

    num_cards = max(3, min(num_cards, 20))

    try:
        result = generate_flashcards(uid, topic, num_cards)
        return jsonify({"success": True, "flashcards": result})
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except Exception as e:
        logger.error(f"Flashcard generation error for user {uid}: {e}")
        return jsonify({"success": False, "error": "Flashcard generation failed."}), 500


@flashcard_bp.route("", methods=["GET"])
@require_auth
def list_flashcards(uid: str):
    try:
        sets = firebase.get_user_flashcards(uid)
        return jsonify({"success": True, "flashcard_sets": sets})
    except Exception as e:
        logger.error(f"List flashcards error: {e}")
        return jsonify({"success": False, "error": "Failed to retrieve flashcards."}), 500

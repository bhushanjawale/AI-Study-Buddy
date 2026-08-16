"""Quiz generation and submission routes."""
from flask import Blueprint, request, jsonify
from backend.quiz.quiz_generator import generate_quiz, submit_quiz
from backend.routes.auth_middleware import require_auth
from backend.utils.logger import get_logger

quiz_bp = Blueprint("quiz", __name__)
logger = get_logger(__name__)


@quiz_bp.route("", methods=["POST"])
@require_auth
def create_quiz(uid: str):
    data = request.get_json(silent=True) or {}
    topic = (data.get("topic") or "").strip()
    difficulty = data.get("difficulty", "medium")
    try:
        num_questions = int(data.get("num_questions", 5))
    except (TypeError, ValueError):
        return jsonify({"success": False, "error": "num_questions must be a number."}), 400
    question_type = data.get("question_type", "mcq")

    if not topic:
        return jsonify({"success": False, "error": "Topic is required."}), 400

    num_questions = max(1, min(num_questions, 20))
    if difficulty not in {"easy", "medium", "hard"}:
        difficulty = "medium"
    if question_type not in {"mcq", "true_false", "short_answer"}:
        question_type = "mcq"

    try:
        quiz = generate_quiz(uid, topic, difficulty, num_questions, question_type)
        return jsonify({"success": True, "quiz": quiz})
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except Exception as e:
        logger.error(f"Quiz generation error for user {uid}: {e}")
        return jsonify({"success": False, "error": "Quiz generation failed. Please try again."}), 500


@quiz_bp.route("/submit", methods=["POST"])
@require_auth
def submit(uid: str):
    data = request.get_json(silent=True) or {}
    quiz_id = data.get("quiz_id", "")
    topic = (data.get("topic") or "").strip()
    answers = data.get("answers", [])
    questions = data.get("questions", [])
    difficulty = data.get("difficulty", "medium")

    if not topic or not answers or not questions:
        return jsonify({"success": False, "error": "topic, answers, and questions are required."}), 400

    try:
        result = submit_quiz(uid, quiz_id, topic, answers, questions, difficulty)
        return jsonify({"success": True, "result": result})
    except Exception as e:
        logger.error(f"Quiz submit error for user {uid}: {e}")
        return jsonify({"success": False, "error": "Failed to submit quiz."}), 500

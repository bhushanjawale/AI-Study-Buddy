"""Progress analytics and personalized recommendation routes."""
from flask import Blueprint, jsonify
from backend.database import firebase
from backend.ai.llm_service import generate_text
from backend.ai.prompt_templates import build_recommendation_prompt
from backend.routes.auth_middleware import require_auth
from backend.utils.logger import get_logger

progress_bp = Blueprint("progress", __name__)
logger = get_logger(__name__)


@progress_bp.route("", methods=["GET"])
@require_auth
def get_progress(uid: str):
    try:
        quiz_results = firebase.get_user_quiz_results(uid)
        documents = firebase.get_user_documents(uid)
        flashcard_sets = firebase.get_user_flashcards(uid)

        stats = _compute_stats(quiz_results, documents, flashcard_sets)
        return jsonify({"success": True, "progress": stats})
    except Exception as e:
        logger.error(f"Progress error for user {uid}: {e}")
        return jsonify({"success": False, "error": "Failed to load progress."}), 500


@progress_bp.route("/recommendations", methods=["GET"])
@require_auth
def get_recommendations(uid: str):
    try:
        quiz_results = firebase.get_user_quiz_results(uid)
        weak_topics = _identify_weak_topics(quiz_results)

        if not quiz_results:
            return jsonify({
                "success": True,
                "recommendations": "Upload study materials and take a quiz to get personalized recommendations.",
                "weak_topics": [],
            })

        prompt = build_recommendation_prompt(weak_topics, quiz_results)
        recommendations = generate_text(prompt, temperature=0.4)

        return jsonify({
            "success": True,
            "recommendations": recommendations,
            "weak_topics": weak_topics,
        })
    except Exception as e:
        logger.error(f"Recommendations error for user {uid}: {e}")
        return jsonify({"success": False, "error": "Failed to generate recommendations."}), 500


# ── Helpers ───────────────────────────────────────────────────────────────────

def _compute_stats(quiz_results: list, documents: list, flashcard_sets: list) -> dict:
    total_quizzes = len(quiz_results)
    avg_accuracy = 0.0
    topic_scores: dict[str, list[float]] = {}

    for r in quiz_results:
        acc = r.get("accuracy", 0)
        topic = r.get("topic", "Unknown")
        topic_scores.setdefault(topic, []).append(acc)

    if total_quizzes > 0:
        avg_accuracy = round(
            sum(r.get("accuracy", 0) for r in quiz_results) / total_quizzes, 1
        )

    topic_averages = {
        topic: round(sum(scores) / len(scores), 1)
        for topic, scores in topic_scores.items()
    }

    weak_topics = _identify_weak_topics(quiz_results)

    return {
        "total_documents": len(documents),
        "total_quizzes": total_quizzes,
        "average_accuracy": avg_accuracy,
        "total_flashcard_sets": len(flashcard_sets),
        "topic_performance": topic_averages,
        "weak_topics": weak_topics,
        "recent_quizzes": quiz_results[:5],
        "recent_documents": documents[:5],
    }


def _identify_weak_topics(quiz_results: list) -> list[str]:
    """Topics with average accuracy below 70%."""
    topic_scores: dict[str, list[float]] = {}
    for r in quiz_results:
        topic = r.get("topic", "Unknown")
        topic_scores.setdefault(topic, []).append(r.get("accuracy", 0))

    weak = [
        topic for topic, scores in topic_scores.items()
        if (sum(scores) / len(scores)) < 70
    ]
    return weak

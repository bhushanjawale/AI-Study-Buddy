"""Chat and summarization routes."""
from flask import Blueprint, request, jsonify
from backend.rag.rag_pipeline import answer_question, get_context_for_topic, build_context_text
from backend.ai.llm_service import generate_text
from backend.ai.prompt_templates import build_summary_prompt
from backend.ai.fallbacks import summarize_context
from backend.database import firebase
from backend.routes.auth_middleware import require_auth
from backend.utils.validators import validate_query
from backend.utils.logger import get_logger

chat_bp = Blueprint("chat", __name__)
logger = get_logger(__name__)


@chat_bp.route("/chat", methods=["POST"])
@require_auth
def chat(uid: str):
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    mode = data.get("mode", "normal")

    ok, err = validate_query(question)
    if not ok:
        return jsonify({"success": False, "error": err}), 400

    valid_modes = {"normal", "simple", "exam", "example", "revision", "quiz"}
    if mode not in valid_modes:
        mode = "normal"

    try:
        result = answer_question(question, uid, mode)

        # Persist chat history
        firebase.save_chat_message(uid, "user", question)
        firebase.save_chat_message(uid, "assistant", result["answer"], result["sources"])

        return jsonify({"success": True, **result})
    except Exception as e:
        logger.error(f"Chat error for user {uid}: {e}")
        return jsonify({"success": False, "error": "AI response failed. Please try again."}), 500


@chat_bp.route("/chat/history", methods=["GET"])
@require_auth
def get_history(uid: str):
    try:
        history = firebase.get_chat_history(uid)
        return jsonify({"success": True, "history": history})
    except Exception as e:
        logger.error(f"Chat history error: {e}")
        return jsonify({"success": False, "error": "Failed to load chat history."}), 500


@chat_bp.route("/chat/clear", methods=["POST"])
@require_auth
def clear_history(uid: str):
    try:
        firebase.clear_chat_history(uid)
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "error": "Failed to clear history."}), 500


@chat_bp.route("/summarize", methods=["POST"])
@require_auth
def summarize(uid: str):
    data = request.get_json(silent=True) or {}
    topic = (data.get("topic") or "").strip()
    summary_type = data.get("summary_type", "bullet")
    document_id = data.get("document_id", "")

    if not topic and not document_id:
        return jsonify({"success": False, "error": "Provide a topic or document_id."}), 400

    valid_types = {"short", "detailed", "bullet", "exam"}
    if summary_type not in valid_types:
        summary_type = "bullet"

    try:
        # Get context from RAG
        query = topic if topic else "main concepts and key points"
        chunks = get_context_for_topic(query, uid, top_k=12)

        if not chunks:
            return jsonify({
                "success": False,
                "error": "No relevant study material found. Upload notes first."
            }), 404

        # Filter by document if specified
        if document_id:
            chunks = [c for c in chunks if c.get("document_id") == document_id]
            if not chunks:
                return jsonify({
                    "success": False,
                    "error": "No content found for the specified document."
                }), 404

        context = build_context_text(chunks)
        prompt = build_summary_prompt(context, summary_type)
        try:
            summary = generate_text(prompt, temperature=0.3)
        except Exception as e:
            logger.warning(f"LLM unavailable; returning note-grounded summary: {e}")
            summary = summarize_context(context, summary_type)

        sources = list({c.get("filename") for c in chunks})
        return jsonify({
            "success": True,
            "summary": summary,
            "summary_type": summary_type,
            "sources": sources,
        })
    except Exception as e:
        logger.error(f"Summarize error for user {uid}: {e}")
        return jsonify({"success": False, "error": "Summarization failed. Please try again."}), 500

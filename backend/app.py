"""
AI-Powered Study Buddy — Flask Application Entry Point
"""
import os
from pathlib import Path
from flask import Flask, jsonify
from flask_cors import CORS
from dotenv import load_dotenv

load_dotenv()


def create_app() -> Flask:
    app = Flask(__name__, static_folder="../frontend", static_url_path="")
    app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-change-in-production")

    # CORS — allow frontend origin
    CORS(app, supports_credentials=True, origins=["http://localhost:3000", "http://127.0.0.1:5500", "null"])

    # Ensure required directories exist
    for folder in ["data/uploads", "data/indexes"]:
        Path(folder).mkdir(parents=True, exist_ok=True)

    # ── Initialize services ───────────────────────────────────────────────────
    with app.app_context():
        _init_services()

    # ── Register blueprints ───────────────────────────────────────────────────
    from backend.routes.auth_routes import auth_bp
    from backend.routes.document_routes import doc_bp
    from backend.routes.chat_routes import chat_bp
    from backend.routes.quiz_routes import quiz_bp
    from backend.routes.flashcard_routes import flashcard_bp
    from backend.routes.progress_routes import progress_bp

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(doc_bp, url_prefix="/api/documents")
    app.register_blueprint(chat_bp, url_prefix="/api")
    app.register_blueprint(quiz_bp, url_prefix="/api/quiz")
    app.register_blueprint(flashcard_bp, url_prefix="/api/flashcards")
    app.register_blueprint(progress_bp, url_prefix="/api/progress")

    # ── Health check ──────────────────────────────────────────────────────────
    @app.route("/api/health")
    def health():
        return jsonify({"status": "ok", "service": "AI Study Buddy"})

    @app.route("/api/debug")
    def debug():
        """Debug endpoint — shows service initialization status."""
        import os
        status = {
            "firebase": False,
            "embeddings": False,
            "vector_store": False,
            "llm": False,
            "llm_provider": os.getenv("LLM_PROVIDER", "groq"),
            "groq_key_set": bool(os.getenv("GROQ_API_KEY")),
            "firebase_sa_set": bool(os.getenv("FIREBASE_SERVICE_ACCOUNT")),
        }
        try:
            from backend.database.firebase import get_db
            get_db()
            status["firebase"] = True
        except Exception as e:
            status["firebase_error"] = str(e)[:200]
        try:
            from backend.rag.embeddings import get_embedding_dim
            get_embedding_dim()
            status["embeddings"] = True
        except Exception as e:
            status["embeddings_error"] = str(e)[:200]
        try:
            from backend.rag.vector_store import _index
            status["vector_store"] = _index is not None
        except Exception as e:
            status["vector_store_error"] = str(e)[:200]
        try:
            from backend.ai.llm_service import _gemini_client, _groq_client
            status["llm"] = _gemini_client is not None or _groq_client is not None
        except Exception as e:
            status["llm_error"] = str(e)[:200]
        return jsonify(status)

    # ── Serve frontend ────────────────────────────────────────────────────────
    @app.route("/")
    def index():
        return app.send_static_file("index.html")

    @app.route("/<path:path>")
    def static_files(path):
        try:
            return app.send_static_file(path)
        except Exception:
            return app.send_static_file("index.html")

    # ── Global error handlers ─────────────────────────────────────────────────
    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"success": False, "error": "Endpoint not found."}), 404

    @app.errorhandler(405)
    def method_not_allowed(e):
        return jsonify({"success": False, "error": "Method not allowed."}), 405

    @app.errorhandler(500)
    def internal_error(e):
        return jsonify({"success": False, "error": "Internal server error."}), 500

    return app


def _init_services():
    """Initialize all services that need to be loaded once at startup."""
    from backend.utils.logger import get_logger
    logger = get_logger("startup")

    try:
        from backend.database.firebase import init_firebase
        init_firebase()
        logger.info("[OK] Firebase initialized")
    except Exception as e:
        logger.error(f"[FAIL] Firebase init failed: {e}")

    try:
        from backend.rag.embeddings import init_embeddings
        init_embeddings()
        logger.info("[OK] Embedding model loaded")
    except Exception as e:
        logger.error(f"[FAIL] Embedding model failed: {e}")

    try:
        from backend.rag.vector_store import init_vector_store
        init_vector_store()
        logger.info("[OK] FAISS vector store ready")
    except Exception as e:
        logger.error(f"[FAIL] Vector store failed: {e}")

    try:
        from backend.ai.llm_service import init_llm
        init_llm()
        logger.info("[OK] LLM (Gemini) initialized")
    except Exception as e:
        logger.error(f"[FAIL] LLM init failed: {e}")


# Create Flask application for Vercel / WSGI
app = create_app()


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    debug = os.getenv("FLASK_ENV") == "development"
    app.run(host="0.0.0.0", port=port, debug=debug)

"""
Entry point -- run from the AI-Study-Buddy directory:
    python run.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.app import create_app

if __name__ == "__main__":
    app = create_app()
    port = int(os.getenv("PORT", 5000))
    debug = os.getenv("FLASK_ENV") == "development"
    print(f"\nAI Study Buddy running at http://localhost:{port}\n")
    app.run(host="0.0.0.0", port=port, debug=debug)

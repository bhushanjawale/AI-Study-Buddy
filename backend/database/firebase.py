import os
import json
from datetime import datetime, timezone
from backend.utils.logger import get_logger

logger = get_logger(__name__)

_db = None
_auth = None


def init_firebase():
    """Initialize Firebase Admin SDK. Called once at app startup."""
    global _db, _auth
    try:
        import firebase_admin
        from firebase_admin import credentials, firestore, auth

        if firebase_admin._apps:
            _db = firestore.client()
            _auth = auth
            return

        service_account_json = os.getenv("FIREBASE_SERVICE_ACCOUNT")
        if not service_account_json:
            raise ValueError("FIREBASE_SERVICE_ACCOUNT env var not set.")

        service_account = json.loads(service_account_json)
        cred = credentials.Certificate(service_account)
        firebase_admin.initialize_app(cred)
        _db = firestore.client()
        _auth = auth
        logger.info("Firebase initialized successfully.")
    except Exception as e:
        logger.error(f"Firebase initialization failed: {e}")
        raise


def get_db():
    if _db is None:
        raise RuntimeError("Firebase not initialized. Call init_firebase() first.")
    return _db


def get_auth():
    if _auth is None:
        raise RuntimeError("Firebase not initialized. Call init_firebase() first.")
    return _auth


# ── User helpers ──────────────────────────────────────────────────────────────

def create_user_profile(uid: str, name: str, email: str) -> None:
    get_db().collection("users").document(uid).set({
        "uid": uid,
        "name": name,
        "email": email,
        "createdAt": datetime.now(timezone.utc).isoformat(),
    })


def get_user_profile(uid: str) -> dict | None:
    doc = get_db().collection("users").document(uid).get()
    return doc.to_dict() if doc.exists else None


# ── Document helpers ──────────────────────────────────────────────────────────

def save_document_meta(doc_meta: dict) -> None:
    get_db().collection("documents").document(doc_meta["document_id"]).set(doc_meta)


def get_user_documents(uid: str) -> list[dict]:
    try:
        docs = (
            get_db().collection("documents")
            .where("uid", "==", uid)
            .order_by("upload_date", direction="DESCENDING")
            .stream()
        )
        return [d.to_dict() for d in docs]
    except Exception as e:
        # Fallback: if composite index is missing, fetch without order_by and sort in Python
        if "requires an index" in str(e):
            logger.warning(f"Composite index missing for documents. Using fallback query for uid={uid}")
            docs = get_db().collection("documents").where("uid", "==", uid).stream()
            result = [d.to_dict() for d in docs]
            # Sort by upload_date in Python instead of Firestore
            result.sort(key=lambda x: x.get("upload_date", ""), reverse=True)
            return result
        # If it's a different error, raise it
        raise


def get_document(document_id: str) -> dict | None:
    doc = get_db().collection("documents").document(document_id).get()
    return doc.to_dict() if doc.exists else None


def delete_document(document_id: str) -> None:
    get_db().collection("documents").document(document_id).delete()


def update_document_status(document_id: str, status: str) -> None:
    get_db().collection("documents").document(document_id).update({
        "processing_status": status
    })


# ── Quiz helpers ──────────────────────────────────────────────────────────────

def save_quiz_result(result: dict) -> None:
    get_db().collection("quiz_results").document(result["quiz_id"]).set(result)


def get_user_quiz_results(uid: str) -> list[dict]:
    try:
        docs = (
            get_db().collection("quiz_results")
            .where("uid", "==", uid)
            .order_by("created_at", direction="DESCENDING")
            .stream()
        )
        return [d.to_dict() for d in docs]
    except Exception as e:
        # Fallback: if composite index is missing, fetch without order_by and sort in Python
        if "requires an index" in str(e):
            logger.warning(f"Composite index missing for quiz_results. Using fallback query for uid={uid}")
            docs = get_db().collection("quiz_results").where("uid", "==", uid).stream()
            result = [d.to_dict() for d in docs]
            result.sort(key=lambda x: x.get("created_at", ""), reverse=True)
            return result
        raise


# ── Flashcard helpers ─────────────────────────────────────────────────────────

def save_flashcards(uid: str, topic: str, cards: list[dict]) -> str:
    """Save a flashcard set and return its ID."""
    from uuid import uuid4
    set_id = str(uuid4())
    get_db().collection("flashcards").document(set_id).set({
        "set_id": set_id,
        "uid": uid,
        "topic": topic,
        "cards": cards,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    return set_id


def get_user_flashcards(uid: str) -> list[dict]:
    try:
        docs = (
            get_db().collection("flashcards")
            .where("uid", "==", uid)
            .order_by("created_at", direction="DESCENDING")
            .stream()
        )
        return [d.to_dict() for d in docs]
    except Exception as e:
        # Fallback: if composite index is missing, fetch without order_by and sort in Python
        if "requires an index" in str(e):
            logger.warning(f"Composite index missing for flashcards. Using fallback query for uid={uid}")
            docs = get_db().collection("flashcards").where("uid", "==", uid).stream()
            result = [d.to_dict() for d in docs]
            result.sort(key=lambda x: x.get("created_at", ""), reverse=True)
            return result
        raise


# ── Chat history helpers ──────────────────────────────────────────────────────

def save_chat_message(uid: str, role: str, content: str, sources: list = None) -> None:
    get_db().collection("chat_history").add({
        "uid": uid,
        "role": role,
        "content": content,
        "sources": sources or [],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })


def get_chat_history(uid: str, limit: int = 20) -> list[dict]:
    docs = (
        get_db().collection("chat_history")
        .where("uid", "==", uid)
        .order_by("timestamp", direction="DESCENDING")
        .limit(limit)
        .stream()
    )
    return list(reversed([d.to_dict() for d in docs]))


def clear_chat_history(uid: str) -> None:
    docs = get_db().collection("chat_history").where("uid", "==", uid).stream()
    for doc in docs:
        doc.reference.delete()


# ── Study session helpers ─────────────────────────────────────────────────────

def save_study_session(session: dict) -> None:
    get_db().collection("study_sessions").document(session["session_id"]).set(session)


def get_user_sessions(uid: str) -> list[dict]:
    docs = (
        get_db().collection("study_sessions")
        .where("uid", "==", uid)
        .order_by("created_at", direction="DESCENDING")
        .stream()
    )
    return [d.to_dict() for d in docs]

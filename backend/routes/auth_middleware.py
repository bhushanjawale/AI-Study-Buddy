"""Auth middleware -- Bearer token verification."""
import os
import json
import base64
from functools import wraps
from flask import request, jsonify
from backend.utils.logger import get_logger

logger = get_logger(__name__)

FLASK_ENV = os.getenv("FLASK_ENV", "production")


def require_auth(f):
    """
    Verify Firebase ID token from Authorization: Bearer <token> header.
    Injects uid as the first argument to the wrapped function.
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return jsonify({"success": False, "error": "Authentication required."}), 401

        id_token = auth_header.split("Bearer ", 1)[1].strip()
        if not id_token:
            return jsonify({"success": False, "error": "Invalid token."}), 401

        uid = _verify_token(id_token)
        if not uid:
            return jsonify({"success": False, "error": "Invalid or expired token."}), 401

        return f(uid, *args, **kwargs)
    return decorated


def _verify_token(id_token: str) -> str | None:
    """
    Try Firebase Admin verify first.
    Fall back to JWT decode (no signature check) in development
    so the app works even if Firebase Admin has issues.
    Returns uid string or None.
    """
    # Method 1: Firebase Admin SDK (production-safe)
    try:
        from backend.database.firebase import get_auth
        auth = get_auth()
        decoded = auth.verify_id_token(id_token, check_revoked=False)
        return decoded["uid"]
    except Exception as e:
        logger.warning(f"Firebase Admin verify failed: {type(e).__name__}: {str(e)[:200]}")

    # Method 2: JWT decode fallback (development only — no signature verification)
    if FLASK_ENV == "development":
        try:
            uid = _decode_jwt_uid(id_token)
            if uid:
                logger.warning(f"Using JWT fallback auth for uid={uid} (dev mode only)")
                return uid
        except Exception as e:
            logger.error(f"JWT fallback decode failed: {e}")

    return None


def _decode_jwt_uid(token: str) -> str | None:
    """
    Decode a Firebase JWT token payload without verifying the signature.
    Only used as fallback in development mode.
    """
    parts = token.split(".")
    if len(parts) != 3:
        return None

    # Decode the payload (second part)
    payload_b64 = parts[1]
    # Add padding
    padding = 4 - len(payload_b64) % 4
    if padding != 4:
        payload_b64 += "=" * padding

    payload_bytes = base64.urlsafe_b64decode(payload_b64)
    payload = json.loads(payload_bytes.decode("utf-8"))

    uid = payload.get("user_id") or payload.get("sub")
    return uid if uid else None

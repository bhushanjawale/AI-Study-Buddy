"""Authentication routes -- register, login, logout, verify."""
from flask import Blueprint, request, jsonify, session
from backend.database import firebase
from backend.utils.logger import get_logger

auth_bp = Blueprint("auth", __name__)
logger = get_logger(__name__)


@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip()
    uid = (data.get("uid") or "").strip()

    if not name or not email:
        return jsonify({"success": False, "error": "Name and email are required."}), 400

    try:
        # If uid not provided, look it up via Admin SDK
        if not uid:
            try:
                auth = firebase.get_auth()
                user = auth.get_user_by_email(email)
                uid = user.uid
            except Exception:
                pass

        if uid:
            firebase.create_user_profile(uid, name, email)
            logger.info(f"User profile saved: uid={uid} email={email}")
            return jsonify({"success": True, "uid": uid, "name": name, "email": email}), 201
        else:
            # Still save what we can — uid will be filled when user first logs in
            logger.warning(f"Could not resolve uid for {email}, profile not saved")
            return jsonify({"success": True, "message": "Registered, profile will sync on login."}), 200
    except Exception as e:
        logger.error(f"Register error: {e}")
        return jsonify({"success": True, "message": "Registered."}), 200


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    id_token = data.get("idToken", "")

    if not id_token:
        return jsonify({"success": False, "error": "ID token required."}), 400

    try:
        auth = firebase.get_auth()
        decoded = auth.verify_id_token(id_token)
        uid = decoded["uid"]
        profile = firebase.get_user_profile(uid)
        session["uid"] = uid
        session.permanent = True
        return jsonify({
            "success": True,
            "uid": uid,
            "name": profile.get("name") if profile else decoded.get("name", ""),
            "email": decoded.get("email", ""),
        })
    except Exception as e:
        logger.error(f"Login verify error: {e}")
        return jsonify({"success": False, "error": "Invalid or expired token."}), 401


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"success": True})


@auth_bp.route("/verify", methods=["POST"])
def verify_token():
    """Verify a Firebase ID token on page load. Returns user info."""
    data = request.get_json(silent=True) or {}
    id_token = data.get("idToken", "")

    if not id_token:
        return jsonify({"success": False, "error": "Token required."}), 400

    from backend.routes.auth_middleware import _verify_token, _decode_jwt_uid
    import os

    # Try Firebase Admin verify
    uid = _verify_token(id_token)

    if not uid:
        return jsonify({"success": False, "error": "Invalid or expired token."}), 401

    try:
        profile = firebase.get_user_profile(uid)

        # Decode email/name from JWT payload as fallback
        name = ""
        email = ""
        try:
            import base64, json
            parts = id_token.split(".")
            if len(parts) == 3:
                pad = parts[1] + "=" * (4 - len(parts[1]) % 4)
                pl = json.loads(base64.urlsafe_b64decode(pad).decode())
                email = pl.get("email", "")
                name = pl.get("name", email.split("@")[0] if email else "Student")
        except Exception:
            pass

        if profile:
            name = profile.get("name", name)
            email = profile.get("email", email)
        else:
            # Auto-create profile
            if email:
                firebase.create_user_profile(uid, name, email)

        return jsonify({"success": True, "uid": uid, "name": name, "email": email})
    except Exception as e:
        logger.error(f"Verify profile error: {e}")
        return jsonify({"success": True, "uid": uid, "name": "", "email": ""})

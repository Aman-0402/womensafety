"""CSRF, rate limits, sessions, access control and response headers."""
import hashlib
import hmac
from functools import wraps

import bcrypt
from flask import abort, current_app, g, jsonify, redirect, request, session, url_for
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_wtf.csrf import CSRFProtect

from . import db, demo

csrf = CSRFProtect()
limiter = Limiter(key_func=get_remote_address)

# bcrypt reads only the first 72 bytes of a password.
MAX_PASSWORD_BYTES = 72

# Checked when the email is unknown, so both cases take similar time.
_DUMMY_HASH = bcrypt.hashpw(b"not-a-real-password", bcrypt.gensalt()).decode()

CSP = (
    "default-src 'self'; img-src 'self' data:; object-src 'none'; "
    "base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
)


def hash_password(password):
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password_hash, password):
    # Truncate so accounts created by older bcrypt versions keep working.
    candidate = password.encode("utf-8")[:MAX_PASSWORD_BYTES]
    matches = bcrypt.checkpw(candidate, (password_hash or _DUMMY_HASH).encode("utf-8"))
    return matches and password_hash is not None


def _fingerprint(password_hash):
    key = current_app.config["SECRET_KEY"].encode()
    return hmac.new(key, password_hash.encode(), hashlib.sha256).hexdigest()


def sign_in(user_id, password_hash):
    session.clear()
    session.permanent = True
    session["user_id"] = user_id
    # Changing the password changes this value and signs out other sessions.
    session["auth"] = _fingerprint(password_hash)


def load_user():
    g.user = None
    if request.endpoint in (None, "static", "main.health", "main.service_worker"):
        return
    user_id = session.get("user_id")
    if user_id is None:
        return
    user = db.query_one(
        "SELECT id, name, email, phone, role, password FROM users WHERE id = %s", (user_id,)
    )
    if not user or not hmac.compare_digest(session.get("auth", ""), _fingerprint(user["password"])):
        session.clear()
        return
    if demo.is_demo(user["email"]) and not demo.enabled():
        session.clear()
        return
    g.user = user


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            if request.path == "/send-sos":
                return jsonify(success=False, message="Log in again to save this alert."), 401
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if g.user["role"] != "admin":
            abort(403)
        return view(*args, **kwargs)

    return wrapped


def register_security(app):
    @app.before_request
    def force_https():
        if app.config["FORCE_HTTPS"] and not request.is_secure:
            return redirect(app.config["APP_BASE_URL"] + request.full_path.rstrip("?"), 308)
        return None

    app.before_request(load_user)

    @app.context_processor
    def current_user():
        user = g.get("user")
        return {
            "current_user": user,
            "demo_enabled": demo.enabled(),
            "demo_session": bool(user) and demo.is_demo(user["email"]),
            "demo_accounts": demo.ACCOUNTS,
            "demo_password": demo.PASSWORD,
        }

    @app.after_request
    def add_headers(response):
        headers = response.headers
        headers["Content-Security-Policy"] = CSP
        headers["X-Content-Type-Options"] = "nosniff"
        headers["X-Frame-Options"] = "DENY"
        # "same-origin" keeps the Referer that CSRF checks need over HTTPS.
        headers["Referrer-Policy"] = "same-origin"
        headers["Permissions-Policy"] = "geolocation=(self), camera=(), microphone=()"
        if app.config["SESSION_COOKIE_SECURE"]:
            headers["Strict-Transport-Security"] = "max-age=31536000"
        if request.endpoint != "static":
            headers["Cache-Control"] = "no-store"
        return response

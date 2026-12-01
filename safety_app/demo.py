"""Ready-made demo accounts.

Their password is public, so they work only where demo mode is on:
  DEMO_MODE=1      always on (use only on a site with no real users)
  DEMO_MODE=0      always off
  DEMO_MODE unset  on for a local SQLite setup opened on this computer
"""
import bcrypt
from flask import current_app, request

from . import db

DOMAIN = "@demo.test"
PASSWORD = "Demo@1234"
ACCOUNTS = {
    "user": {"email": "user@demo.test", "name": "Demo User", "role": "user"},
    "admin": {"email": "admin@demo.test", "name": "Demo Admin", "role": "admin"},
}
LOCAL_ADDRESSES = {"127.0.0.1", "::1"}
LOCAL_HOSTS = {"127.0.0.1", "localhost", "[::1]"}
SAMPLE_TIPS = (
    ("Share your trip", "Tell a trusted person your route and when you expect to arrive."),
    ("Stay aware", "Keep your phone charged and watch your surroundings."),
)


def _hash(password):
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def is_demo(email):
    return email.lower().endswith(DOMAIN)


def enabled():
    config = current_app.config
    mode = config["DEMO_MODE"]
    if mode in ("0", "1"):
        return mode == "1"
    production = config["TRUST_PROXY"] or config["FORCE_HTTPS"] or config["SESSION_COOKIE_SECURE"]
    if config["DB_ENGINE"] != "sqlite" or production:
        return False
    # Both checks: a tunnel connects locally but is opened under a public host name.
    host = request.host.rsplit(":", 1)[0] if not request.host.endswith("]") else request.host
    return request.remote_addr in LOCAL_ADDRESSES and host in LOCAL_HOSTS


def _find(email):
    return db.query_one("SELECT id, password FROM users WHERE email = %s", (email,))


def _create(account):
    try:
        db.execute(
            "INSERT INTO users (name, email, phone, password, role) VALUES (%s, %s, %s, %s, %s)",
            (account["name"], account["email"], "0000000000", _hash(PASSWORD), account["role"]),
        )
    except db.IntegrityError:
        return  # Another request created it first.
    if account["role"] == "user":
        # 0000000000 cannot be dialled, so trying the Call button disturbs nobody.
        db.execute(
            "INSERT INTO emergency_contacts (user_id, contact_name, phone, relationship) "
            "VALUES (%s, %s, %s, %s)",
            (_find(account["email"])["id"], "Sample Contact", "0000000000", "Friend"),
        )


def ensure_accounts():
    """Create any missing demo account, plus sample tips when there are none."""
    created = False
    for account in ACCOUNTS.values():
        if not _find(account["email"]):
            _create(account)
            created = True
    if created and not db.query_one("SELECT id FROM safety_tips LIMIT 1"):
        for tip in SAMPLE_TIPS:
            db.execute("INSERT INTO safety_tips (title, description) VALUES (%s, %s)", tip)


def account(role):
    return _find(ACCOUNTS[role]["email"])

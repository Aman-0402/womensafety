"""Account data operations shared by web views and command line tools."""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from . import db

RESET_MINUTES = 30


def _token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def create_reset_token(user_id):
    """Return a new single-use token and cancel any earlier ones."""
    token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(minutes=RESET_MINUTES)
    with db.transaction() as cursor:
        cursor.execute("DELETE FROM password_resets WHERE user_id = %s", (user_id,))
        cursor.execute(
            "INSERT INTO password_resets (user_id, token_hash, expires_at) "
            "VALUES (%s, %s, %s)",
            (user_id, _token_hash(token), expires.strftime(db.TIME_FORMAT)),
        )
    return token


def token_is_valid(token):
    row = db.query_one(
        "SELECT id FROM password_resets WHERE token_hash = %s "
        "AND used_at IS NULL AND expires_at > UTC_TIMESTAMP()",
        (_token_hash(token),),
    )
    return row is not None


def reset_password(token, password_hash):
    """Claim the token and set the password in one transaction. True on success."""
    with db.transaction() as cursor:
        cursor.execute(
            "UPDATE password_resets SET used_at = UTC_TIMESTAMP() WHERE token_hash = %s "
            "AND used_at IS NULL AND expires_at > UTC_TIMESTAMP()",
            (_token_hash(token),),
        )
        if cursor.rowcount != 1:
            return False
        cursor.execute(
            "UPDATE users SET password = %s "
            "WHERE id = (SELECT user_id FROM password_resets WHERE token_hash = %s)",
            (password_hash, _token_hash(token)),
        )
    return True


def delete_account(user_id):
    with db.transaction() as cursor:
        for sql in (
            "DELETE FROM password_resets WHERE user_id = %s",
            "DELETE FROM sos_alerts WHERE user_id = %s",
            "DELETE FROM emergency_contacts WHERE user_id = %s",
            "DELETE FROM users WHERE id = %s",
        ):
            cursor.execute(sql, (user_id,))

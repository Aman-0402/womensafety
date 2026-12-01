"""Settings come from environment variables (and .env during development)."""
import os
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _flag(name):
    return os.environ.get(name, "0") == "1"


def load_config():
    env = os.environ.get
    return {
        "SECRET_KEY": env("SECRET_KEY", ""),
        "DB_ENGINE": env("DB_ENGINE", "sqlite").lower(),
        "SQLITE_PATH": str(ROOT / env("SQLITE_PATH", "instance/women_safety.db")),
        "DB_HOST": env("DB_HOST", "127.0.0.1"),
        "DB_PORT": int(env("DB_PORT", "3306")),
        "DB_USER": env("DB_USER", "root"),
        "DB_PASSWORD": env("DB_PASSWORD", ""),
        "DB_NAME": env("DB_NAME", "women_safety"),
        "DB_POOL_SIZE": int(env("DB_POOL_SIZE", "10")),
        "APP_BASE_URL": env("APP_BASE_URL", "http://127.0.0.1:5000").rstrip("/"),
        "DEMO_MODE": env("DEMO_MODE", ""),
        "MIN_AGE": int(env("MIN_AGE", "18")),
        "PHONE_COUNTRY_CODE": env("PHONE_COUNTRY_CODE", "91"),
        "PRIVACY_CONTACT_EMAIL": env("PRIVACY_CONTACT_EMAIL", ""),
        "SMTP_HOST": env("SMTP_HOST", ""),
        "SMTP_PORT": int(env("SMTP_PORT", "587")),
        "SMTP_USER": env("SMTP_USER", ""),
        "SMTP_PASSWORD": env("SMTP_PASSWORD", ""),
        "MAIL_FROM": env("MAIL_FROM", ""),
        "FORCE_HTTPS": _flag("FORCE_HTTPS"),
        "TRUST_PROXY": _flag("TRUST_PROXY"),
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": _flag("SESSION_COOKIE_SECURE"),
        "PERMANENT_SESSION_LIFETIME": timedelta(hours=12),
        "MAX_CONTENT_LENGTH": 64 * 1024,
        "SEND_FILE_MAX_AGE_DEFAULT": timedelta(days=1),
        "RATELIMIT_STORAGE_URI": env("RATELIMIT_STORAGE_URI", "memory://"),
        "RATELIMIT_ENABLED": True,
        "RATELIMIT_HEADERS_ENABLED": True,
    }

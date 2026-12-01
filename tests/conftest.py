"""Every test runs on SQLite and on MySQL, in throwaway databases.

For MySQL set TEST_DB_HOST, TEST_DB_PORT, TEST_DB_USER and TEST_DB_PASSWORD.
If no server answers, the MySQL tests are skipped (set TEST_REQUIRE_MYSQL=1 to fail instead).
"""
import os
import sys
from pathlib import Path

import mysql.connector
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))
os.environ.setdefault("SECRET_KEY", "test-only-secret-key-" + "x" * 32)
# Importing the app must never touch a real database.
os.environ["DB_ENGINE"] = "mysql"

from safety_app import create_app  # noqa: E402
from safety_app.db import connection_settings  # noqa: E402
from safety_app.migrations import migrate  # noqa: E402
from safety_app.security import limiter  # noqa: E402

PASSWORD = "correct-horse-1"
TABLES = ("password_resets", "sos_alerts", "emergency_contacts", "safety_tips", "users")

DB_SETTINGS = {
    "DB_HOST": os.environ.get("TEST_DB_HOST", "127.0.0.1"),
    "DB_PORT": int(os.environ.get("TEST_DB_PORT", "3306")),
    "DB_USER": os.environ.get("TEST_DB_USER", "root"),
    "DB_PASSWORD": os.environ.get("TEST_DB_PASSWORD", ""),
    "DB_NAME": "women_safety_test",
}


def raw_connection(config):
    return mysql.connector.connect(**connection_settings(config, with_database=False))


def mysql_unavailable():
    try:
        raw_connection(DB_SETTINGS).close()
    except mysql.connector.Error as error:
        return f"MySQL is not available (errno {error.errno})"
    return None


def drop_database(config, name):
    assert name.endswith("_test"), "Refusing to drop a database that is not a test database."
    conn = raw_connection(config)
    conn.cursor().execute(f"DROP DATABASE IF EXISTS `{name}`")
    conn.close()


@pytest.fixture(scope="session", params=["sqlite", "mysql"])
def app(request, tmp_path_factory):
    engine = request.param
    if engine == "mysql" and (reason := mysql_unavailable()):
        if os.environ.get("TEST_REQUIRE_MYSQL") == "1":
            pytest.fail(reason)
        pytest.skip(reason)
    application = create_app(
        {
            **DB_SETTINGS,
            "DB_ENGINE": engine,
            "SQLITE_PATH": str(tmp_path_factory.mktemp(engine) / "test.db"),
            "TESTING": False,
            "DB_POOL_SIZE": 4,
            "WTF_CSRF_ENABLED": False,
            "APP_BASE_URL": "http://app.test",
            "SESSION_COOKIE_SECURE": False,
            "FORCE_HTTPS": False,
            "SMTP_HOST": "",
            "MIN_AGE": 18,
            "DEMO_MODE": "0",
        }
    )
    if engine == "mysql":
        drop_database(application.config, DB_SETTINGS["DB_NAME"])
        migrate(application.config)
    yield application
    if engine == "mysql":
        drop_database(application.config, DB_SETTINGS["DB_NAME"])


@pytest.fixture(autouse=True)
def clean(app):
    from safety_app import db

    with app.app_context():
        for table in TABLES:
            db.execute(f"DELETE FROM {table}")
    limiter.enabled = False
    yield
    limiter.enabled = False


@pytest.fixture
def query(app):
    from safety_app import db

    def run(sql, params=()):
        with app.app_context():
            return db.query_all(sql, params)

    return run


def register(client, email="asha@example.com", **changes):
    form = {
        "name": "Asha",
        "email": email,
        "phone": "9000000000",
        "birth_date": "1995-05-05",
        "password": PASSWORD,
        "confirm_password": PASSWORD,
    }
    form.update(changes)
    return client.post("/register", data=form)


def log_in(client, email="asha@example.com", password=PASSWORD):
    return client.post("/login", data={"email": email, "password": password})


@pytest.fixture
def make_user(app, query):
    def make(email="asha@example.com", admin=False):
        client = app.test_client()
        assert register(client, email).status_code == 302
        if admin:
            from safety_app import db

            with app.app_context():
                db.execute("UPDATE users SET role = 'admin' WHERE email = %s", (email,))
        assert log_in(client, email).status_code == 302
        return client

    return make

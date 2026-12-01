import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pytest

from conftest import drop_database, raw_connection
from safety_app.migrations import migrate


def test_public_pages(app):
    client = app.test_client()
    for path in ("/", "/login", "/register", "/privacy", "/forgot-password"):
        assert client.get(path).status_code == 200, path
    for path in ("/dashboard", "/contacts", "/profile", "/safety", "/alert-history", "/admin/dashboard"):
        assert client.get(path).status_code == 302, path


def test_sos_is_saved(make_user, query):
    client = make_user()
    response = client.post("/send-sos", json={"latitude": 23.2599, "longitude": 77.4126, "accuracy": 12})
    assert response.get_json()["success"] is True
    assert "Nobody has been told" in response.get_json()["message"]
    assert "23.2599" in client.get("/alert-history").text
    assert len(query("SELECT id FROM sos_alerts")) == 1


@pytest.mark.parametrize(
    "body",
    [
        None,
        [1, 2],
        "text",
        {},
        {"latitude": 999, "longitude": 0},
        {"latitude": "nan", "longitude": 0},
        {"latitude": 0, "longitude": 0, "accuracy": "nan"},
        {"latitude": 0, "longitude": 0, "accuracy": "inf"},
        {"latitude": 0, "longitude": 0, "accuracy": -1},
        {"latitude": 10**400, "longitude": 0},
    ],
)
def test_sos_rejects_bad_data(make_user, query, body):
    assert make_user().post("/send-sos", json=body).status_code == 400
    assert query("SELECT id FROM sos_alerts") == []


def test_sos_needs_login(app):
    response = app.test_client().post("/send-sos", json={"latitude": 1, "longitude": 1})
    assert response.status_code == 401
    assert response.get_json()["success"] is False


def test_contacts_belong_to_their_owner(make_user, query):
    owner = make_user("owner@example.com")
    other = make_user("other@example.com")
    owner.post("/contacts", data={"contact_name": "Mum", "phone": "9111111111", "relationship": "Mother"})
    contact_id = query("SELECT id FROM emergency_contacts")[0]["id"]
    assert "Mum" not in other.get("/contacts").text
    other.post(f"/delete-contact/{contact_id}")
    assert len(query("SELECT id FROM emergency_contacts")) == 1
    assert "sms:+919111111111" in owner.get("/dashboard").text
    owner.post(f"/delete-contact/{contact_id}")
    assert query("SELECT id FROM emergency_contacts") == []


def test_contact_relationship_must_be_listed(make_user, query):
    make_user().post("/contacts", data={"contact_name": "X", "phone": "9111111111", "relationship": "Boss"})
    assert query("SELECT id FROM emergency_contacts") == []


def test_alerts_belong_to_their_owner(make_user, query):
    owner = make_user("owner@example.com")
    other = make_user("other@example.com")
    owner.post("/send-sos", json={"latitude": 11.987654, "longitude": 22.5})
    alert_id = query("SELECT id FROM sos_alerts")[0]["id"]
    assert "11.987654" not in other.get("/alert-history").text
    other.post(f"/delete-alert/{alert_id}")
    assert len(query("SELECT id FROM sos_alerts")) == 1
    owner.post(f"/delete-alert/{alert_id}")
    assert query("SELECT id FROM sos_alerts") == []


def test_admin_pages_are_admin_only(make_user):
    client = make_user()
    for path in ("/admin/dashboard", "/admin/tips"):
        assert client.get(path).status_code == 403
    assert client.post("/delete-tip/1").status_code == 403
    assert client.post("/admin/tips", data={"title": "a", "description": "b"}).status_code == 403


def test_admin_manages_tips(make_user, query):
    admin = make_user("admin@example.com", admin=True)
    admin.post("/admin/tips", data={"title": "Share your trip", "description": "Tell someone."})
    admin.post("/admin/tips", data={"title": "x" * 151, "description": "Too long"})
    tips = query("SELECT id FROM safety_tips")
    assert len(tips) == 1
    assert "Share your trip" in make_user("user@example.com").get("/safety").text
    admin.post(f"/delete-tip/{tips[0]['id']}")
    assert query("SELECT id FROM safety_tips") == []


def test_admin_dashboard_handles_odd_page_numbers(make_user):
    admin = make_user(admin=True)
    for value in ("0", "-5", "abc", "99999999999999999999"):
        assert admin.get(f"/admin/dashboard?users_page={value}&alerts_page={value}").status_code == 200


def test_migrations_run_once(app):
    assert migrate(app.config) == []


def test_sos_time_is_current_utc(make_user, query):
    make_user().post("/send-sos", json={"latitude": 1, "longitude": 2})
    saved = query("SELECT created_at FROM sos_alerts")[0]["created_at"]
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    assert abs((now - saved).total_seconds()) < 60


def test_sqlite_backup(app, make_user):
    if app.config["DB_ENGINE"] != "sqlite":
        pytest.skip("SQLite only")
    make_user()
    result = app.test_cli_runner().invoke(args=["backup-db"])
    assert result.exit_code == 0, result.output
    target = Path(result.output.split("to ", 1)[1].strip())
    copy = sqlite3.connect(target)
    assert copy.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1
    copy.close()
    target.unlink()


def test_migrations_upgrade_a_hand_made_database(app):
    if app.config["DB_ENGINE"] != "mysql":
        pytest.skip("MySQL only")
    name = "women_safety_legacy_test"
    config = {**app.config, "DB_NAME": name}
    drop_database(config, name)
    conn = raw_connection(config)
    cursor = conn.cursor()
    cursor.execute(f"CREATE DATABASE {name}")
    cursor.execute(f"USE {name}")
    cursor.execute(
        "CREATE TABLE users (id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(100) NOT NULL,"
        " email VARCHAR(100) UNIQUE NOT NULL, phone VARCHAR(15) NOT NULL,"
        " password VARCHAR(255) NOT NULL, role VARCHAR(20) DEFAULT 'user',"
        " created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"
    )
    cursor.execute(
        "CREATE TABLE sos_alerts (id INT AUTO_INCREMENT PRIMARY KEY, user_id INT NOT NULL,"
        " latitude DECIMAL(10,7), longitude DECIMAL(10,7), message VARCHAR(255),"
        " status VARCHAR(30) DEFAULT 'Active', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,"
        " FOREIGN KEY (user_id) REFERENCES users(id))"
    )
    cursor.execute("INSERT INTO users (name, email, phone, password) VALUES ('a','a@b.co','1','x')")
    cursor.execute("INSERT INTO sos_alerts (user_id, latitude, longitude) VALUES (LAST_INSERT_ID(), 1, 2)")
    conn.commit()
    try:
        assert migrate(config) == [1, 2, 3]
        assert migrate(config) == []
        cursor.execute("SELECT accuracy, latitude FROM sos_alerts")
        assert cursor.fetchall() == [(None, 1)]
    finally:
        conn.close()
        drop_database(config, name)

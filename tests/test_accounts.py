from datetime import date

import pytest

from conftest import PASSWORD, log_in, register
from safety_app import accounts, auth


@pytest.mark.parametrize(
    "changes",
    [
        {"name": ""},
        {"email": "not-an-email"},
        {"phone": "123"},
        {"phone": "१२३४५६७८९०"},
        {"birth_date": ""},
        {"birth_date": "2999-01-01"},
        {"password": "short", "confirm_password": "short"},
        {"password": "a" * 80, "confirm_password": "a" * 80},
        {"confirm_password": "different-password"},
    ],
)
def test_registration_rejects_bad_input(app, query, changes):
    assert register(app.test_client(), **changes).status_code == 400
    assert query("SELECT id FROM users") == []


def test_under_age_is_refused_and_cannot_retry(app, query):
    client = app.test_client()
    child = date.today().replace(year=date.today().year - 10, day=1).isoformat()
    assert register(client, birth_date=child).status_code == 400
    assert register(client).status_code == 400
    assert query("SELECT id FROM users") == []


def test_duplicate_email(app):
    client = app.test_client()
    assert register(client).status_code == 302
    assert register(client).status_code == 400


def test_password_is_hashed_and_birth_date_not_stored(app, query):
    register(app.test_client())
    user = query("SELECT * FROM users")[0]
    assert user["password"].startswith("$2")
    assert "birth_date" not in user


def test_login(app):
    client = app.test_client()
    register(client)
    assert log_in(client, password="wrong-password").status_code == 401
    assert log_in(client, email="nobody@example.com").status_code == 401
    assert log_in(client, password="a" * 200).status_code == 401
    assert log_in(client).status_code == 302
    assert client.get("/dashboard").status_code == 200


def test_password_change_signs_out_other_sessions(app, make_user):
    first = make_user()
    second = app.test_client()
    log_in(second)
    new = "another-password-2"
    first.post("/change-password", data={
        "current_password": PASSWORD, "new_password": new, "confirm_password": new})
    assert first.get("/dashboard").status_code == 200
    assert second.get("/dashboard").status_code == 302
    assert log_in(second, password=new).status_code == 302


def test_wrong_current_password_changes_nothing(app, make_user):
    client = make_user()
    client.post("/change-password", data={
        "current_password": "nope-nope-nope", "new_password": "x" * 10, "confirm_password": "x" * 10})
    assert log_in(app.test_client()).status_code == 302


def _reset_token(app, query):
    user_id = query("SELECT id FROM users")[0]["id"]
    with app.app_context():
        return accounts.create_reset_token(user_id)


def test_reset_link_works_once(app, query):
    client = app.test_client()
    register(client)
    token = _reset_token(app, query)
    form = {"new_password": "brand-new-pass", "confirm_password": "brand-new-pass"}
    assert client.post(f"/reset-password/{token}", data=form).headers["Location"].endswith("/login")
    again = client.post(f"/reset-password/{token}", data=form)
    assert again.headers["Location"].endswith("/forgot-password")
    assert log_in(client, password="brand-new-pass").status_code == 302


def test_expired_and_replaced_links_fail(app, query):
    client = app.test_client()
    register(client)
    old = _reset_token(app, query)
    new = _reset_token(app, query)
    assert client.get(f"/reset-password/{old}").status_code == 302
    assert client.get(f"/reset-password/{new}").status_code == 200
    from safety_app import db

    with app.app_context():
        db.execute("UPDATE password_resets SET expires_at = UTC_TIMESTAMP() - INTERVAL 1 MINUTE")
    assert client.get(f"/reset-password/{new}").status_code == 302


def test_reset_token_is_stored_hashed(app, query):
    register(app.test_client())
    token = _reset_token(app, query)
    assert query("SELECT token_hash FROM password_resets")[0]["token_hash"] != token


def test_forgot_password_gives_same_answer(app, monkeypatch):
    sent = []
    monkeypatch.setitem(app.config, "SMTP_HOST", "smtp.test")
    monkeypatch.setitem(app.config, "MAIL_FROM", "app@example.com")
    monkeypatch.setattr(auth, "send_reset_email", lambda config, to, link: sent.append((to, link)))
    client = app.test_client()
    register(client)
    pages = [
        client.post("/forgot-password", data={"email": email}, follow_redirects=True).text
        for email in ("asha@example.com", "nobody@example.com")
    ]
    for page in pages:
        assert "reset link is on its way" in page
    assert [to for to, _ in sent] == ["asha@example.com"]
    assert sent[0][1].startswith("http://app.test/reset-password/")


def test_forgot_password_without_email_setup(app):
    assert "set up on this server" in app.test_client().get("/forgot-password").text


def test_delete_account_removes_all_data(make_user, query):
    client = make_user()
    client.post("/contacts", data={"contact_name": "Mum", "phone": "9111111111", "relationship": "Mother"})
    client.post("/send-sos", json={"latitude": 1, "longitude": 2})

    client.post("/account/delete", data={"password": "wrong-password"})
    assert len(query("SELECT id FROM users")) == 1

    client.post("/account/delete", data={"password": PASSWORD})
    for table in ("users", "emergency_contacts", "sos_alerts"):
        assert query(f"SELECT id FROM {table}") == []


def test_last_admin_cannot_delete_account(make_user, query):
    client = make_user(admin=True)
    client.post("/account/delete", data={"password": PASSWORD})
    assert len(query("SELECT id FROM users")) == 1


def test_command_line_tools(app, query):
    register(app.test_client())
    runner = app.test_cli_runner()
    assert runner.invoke(args=["make-admin", "asha@example.com"]).exit_code == 0
    assert query("SELECT role FROM users")[0]["role"] == "admin"
    link = runner.invoke(args=["reset-link", "asha@example.com"]).output.splitlines()[0]
    assert link.startswith("http://app.test/reset-password/")
    assert runner.invoke(args=["make-admin", "nobody@example.com"]).exit_code != 0

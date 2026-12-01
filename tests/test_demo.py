import pytest

from conftest import register
from safety_app import demo

ADMIN, USER = "admin@demo.test", "user@demo.test"


def sign_in(client, email):
    return client.post("/login", data={"email": email, "password": demo.PASSWORD})


@pytest.fixture
def mode(app, monkeypatch):
    def set_mode(value, **config):
        monkeypatch.setitem(app.config, "DEMO_MODE", value)
        for key, item in config.items():
            monkeypatch.setitem(app.config, key, item)

    return set_mode


def test_login_page_offers_the_demo(app, mode, query):
    mode("1")
    page = app.test_client().get("/login").text
    assert USER in page and demo.PASSWORD in page and "Enter as admin" in page
    assert len(query("SELECT id FROM users")) == 2
    app.test_client().get("/login")
    assert len(query("SELECT id FROM users")) == 2
    assert len(query("SELECT id FROM emergency_contacts")) == 1


def test_one_tap_and_typed_login(app, mode):
    mode("1")
    client = app.test_client()
    assert client.post("/demo-login", data={"role": "user"}).headers["Location"].endswith("/dashboard")
    assert "Demo account" in client.get("/dashboard").text
    admin = app.test_client()
    admin.post("/demo-login", data={"role": "admin"})
    assert admin.get("/admin/dashboard").status_code == 200
    assert sign_in(app.test_client(), USER).status_code == 302
    assert client.post("/demo-login", data={"role": "root"}).status_code == 404


def test_turning_demo_off_locks_the_accounts(app, mode):
    mode("1")
    admin = app.test_client()
    admin.post("/demo-login", data={"role": "admin"})
    mode("0")
    assert admin.get("/admin/dashboard").status_code == 302
    assert sign_in(app.test_client(), ADMIN).status_code == 401
    assert app.test_client().post("/demo-login", data={"role": "admin"}).status_code == 404
    assert demo.PASSWORD not in app.test_client().get("/login").text


def test_default_is_local_sqlite_only(app, mode):
    mode("")
    client = app.test_client()
    local = demo.PASSWORD in client.get("/login").text
    assert local is (app.config["DB_ENGINE"] == "sqlite")
    remote = client.get("/login", environ_overrides={"REMOTE_ADDR": "203.0.113.9"})
    tunnel = client.get("/login", base_url="http://public.example.com")
    assert demo.PASSWORD not in remote.text + tunnel.text


@pytest.mark.parametrize("flag", ["TRUST_PROXY", "FORCE_HTTPS", "SESSION_COOKIE_SECURE"])
def test_default_is_off_with_production_settings(app, mode, flag):
    mode("", **{flag: True})
    response = app.test_client().get("/login", base_url="https://localhost")
    assert demo.PASSWORD not in response.text


def test_demo_accounts_cannot_be_broken(app, mode, query):
    mode("1")
    client = app.test_client()
    client.post("/demo-login", data={"role": "user"})
    client.post("/account/delete", data={"password": demo.PASSWORD})
    client.post("/change-password", data={
        "current_password": demo.PASSWORD, "new_password": "x" * 10, "confirm_password": "x" * 10})
    assert sign_in(app.test_client(), USER).status_code == 302


def test_demo_addresses_cannot_be_registered(app, query):
    assert register(app.test_client(), "someone@demo.test").status_code == 400
    assert query("SELECT id FROM users") == []

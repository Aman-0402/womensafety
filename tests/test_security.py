import re

import pytest

from conftest import PASSWORD, ROOT_DIR, log_in, register
from safety_app import create_app
from safety_app.security import limiter


def test_secret_key_is_required():
    with pytest.raises(RuntimeError):
        create_app({"SECRET_KEY": "short"})


def test_unknown_database_engine_is_refused():
    with pytest.raises(RuntimeError):
        create_app({"DB_ENGINE": "oracle"})


def test_huge_record_id_is_not_found(make_user):
    client = make_user()
    for path in ("/delete-contact/", "/delete-alert/"):
        assert client.post(path + "9" * 30).status_code == 404


def test_security_headers(app):
    response = app.test_client().get("/")
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Cache-Control"] == "no-store"


def test_pages_have_nothing_the_csp_would_block(make_user):
    client = make_user(admin=True)
    for path in ("/", "/dashboard", "/contacts", "/profile", "/admin/dashboard", "/admin/tips",
                 "/live-location", "/alert-history", "/safety", "/change-password", "/privacy"):
        html = client.get(path).get_data(as_text=True)
        assert not re.search(r"<script(?![^>]*\bsrc=)", html), path
        assert not re.search(r"\s(style|on\w+)=", html), path


def test_debug_route_is_gone(app):
    assert app.test_client().get("/test-db").status_code == 404


def test_csrf_is_enforced(app, monkeypatch):
    monkeypatch.setitem(app.config, "WTF_CSRF_ENABLED", True)
    client = app.test_client()
    assert register(client).status_code == 400
    token = re.search(r'name="csrf-token" content="([^"]+)"', client.get("/register").text).group(1)
    assert register(client, csrf_token=token).status_code == 302


def test_failed_logins_are_rate_limited(app):
    client = app.test_client()
    register(client)
    limiter.enabled = True
    limiter.reset()
    codes = [log_in(client, password="wrong-password").status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]
    # Another account from the same address is not locked out.
    assert log_in(client, email="other@example.com").status_code == 401


def test_logout_needs_post(make_user):
    client = make_user()
    assert client.get("/logout").status_code == 405
    assert client.post("/logout").status_code == 302
    assert client.get("/dashboard").status_code == 302


def test_user_input_is_escaped(make_user):
    client = make_user()
    client.post("/profile", data={"name": "<script>alert(1)</script>", "phone": "9000000000"})
    html = client.get("/profile").text
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


def test_database_failure_hides_details(app, monkeypatch):
    import mysql.connector

    from safety_app import db

    def broken(*args, **kwargs):
        raise mysql.connector.OperationalError("secret-host refused connection")

    monkeypatch.setattr(db, "query_one", broken)
    response = log_in(app.test_client(), password=PASSWORD)
    assert response.status_code == 503
    assert "secret-host" not in response.text
    assert app.test_client().get("/healthz").status_code == 503


def test_health(app):
    assert app.test_client().get("/healthz").get_json() == {"status": "ok"}


def test_static_files_stay_small():
    static = ROOT_DIR / "static"
    code = [*static.glob("css/*.css"), *static.glob("js/*.js")]
    assert sum(path.stat().st_size for path in code) < 60 * 1024
    assert sum(path.stat().st_size for path in static.glob("fonts/*.woff2")) < 140 * 1024
    for image in static.glob("img/*"):
        assert image.stat().st_size < 240 * 1024, image.name


def test_photos_are_credited(app):
    html = app.test_client().get("/credits").text
    for name in {path.name.rsplit("-", 1)[0] for path in (ROOT_DIR / "static/img").glob("*.webp")}:
        assert (ROOT_DIR / "safety_app/photo_credits.json").read_text(encoding="utf-8").count(f'"{name}"') == 1
    assert html.count("CC BY") >= 3


def test_installable_app_files(app):
    client = app.test_client()
    worker = client.get("/sw.js")
    assert worker.status_code == 200 and "javascript" in worker.content_type
    manifest = client.get("/static/manifest.webmanifest").get_json(force=True)
    assert manifest["display"] == "standalone"
    for entry in manifest["icons"]:
        assert client.get(entry["src"]).status_code == 200
    assert "tel:112" in client.get("/static/offline.html").text


def test_service_worker_never_stores_pages():
    worker = (ROOT_DIR / "static/sw.js").read_text(encoding="utf-8")
    assert "/dashboard" not in worker and "cache.put(url.pathname" in worker

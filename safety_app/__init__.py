"""Application factory."""
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, render_template, request, url_for
from flask_wtf.csrf import CSRFError
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from . import admin, auth, cli, db, main
from .config import load_config
from .migrations import migrate
from .security import csrf, limiter, register_security

ROOT = Path(__file__).resolve().parent.parent
log = logging.getLogger(__name__)

ERRORS = {
    400: ("That request didn't go through", "The page may have expired. Go back, reload and try again."),
    403: ("You don't have access", "This page is for administrators."),
    404: ("Page not found", "Check the address, or go back to your home page."),
    405: ("That action isn't allowed here", "Go back and use the buttons on the page."),
    413: ("That was too large", "Shorten what you entered and try again."),
    429: ("Too many attempts", "Wait a few minutes, then try again."),
    500: ("Something went wrong", "Try again. If it keeps happening, tell the administrator."),
    503: ("The service is unavailable", "We can't reach the database right now. Try again shortly."),
}


def create_app(overrides=None):
    load_dotenv(ROOT / ".env")

    app = Flask(__name__, template_folder=str(ROOT / "templates"), static_folder=str(ROOT / "static"))
    app.config.update(load_config())
    app.config.update(overrides or {})

    if len(app.config["SECRET_KEY"]) < 32:
        raise RuntimeError(
            "SECRET_KEY must be set to at least 32 characters. Copy .env.example to .env and fill it in."
        )

    if app.config["DB_ENGINE"] not in db.ENGINES:
        raise RuntimeError("DB_ENGINE must be 'sqlite' or 'mysql'.")
    if app.config["DB_ENGINE"] == "sqlite":
        # A local file needs no separate setup step.
        migrate(app.config)

    if app.config["TRUST_PROXY"]:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    csrf.init_app(app)
    limiter.init_app(app)
    db.init_app(app)
    register_security(app)
    app.register_blueprint(main.bp)
    app.register_blueprint(auth.bp)
    app.register_blueprint(admin.bp)
    cli.register(app)

    @app.url_defaults
    def version_static_files(endpoint, values):
        """Add ?v=<mtime> so cached files refresh after an update."""
        if endpoint == "static" and "filename" in values:
            path = os.path.join(app.static_folder, values["filename"])
            if os.path.isfile(path):
                values["v"] = int(os.stat(path).st_mtime)

    register_error_handlers(app)
    return app


def _error_response(code):
    title, detail = ERRORS.get(code, ERRORS[500])
    if request.path == "/send-sos":
        return jsonify(success=False, message=f"{title}. {detail}"), code
    return render_template("error.html", code=code, title=title, detail=detail), code


def register_error_handlers(app):
    @app.errorhandler(CSRFError)
    def handle_csrf(error):
        return _error_response(400)

    @app.errorhandler(HTTPException)
    def handle_http(error):
        if error.code and error.code < 400:
            return redirect(error.get_response().headers.get("Location", url_for("main.home")), error.code)
        return _error_response(error.code or 500)

    def handle_database(error):
        # The message can contain personal data, so log only the error type and number.
        log.error("Database error: %s errno=%s", type(error).__name__, getattr(error, "errno", None))
        return _error_response(503)

    for error_class in db.DatabaseError:
        app.register_error_handler(error_class, handle_database)

    @app.errorhandler(Exception)
    def handle_unexpected(error):
        log.exception("Unhandled error")
        return _error_response(500)

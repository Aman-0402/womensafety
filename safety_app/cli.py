"""Command line tools: flask --app app <command>."""
import sqlite3
from datetime import datetime
from pathlib import Path

import click
from flask import url_for

from . import accounts, db
from .migrations import migrate


def _user_id(email):
    user = db.query_one("SELECT id FROM users WHERE email = %s", (email.strip().lower(),))
    if not user:
        raise click.ClickException("No account uses that email. Register it in the app first.")
    return user["id"]


def register(app):
    @app.cli.command("init-db")
    def init_db():
        """Create or update the database tables."""
        applied = migrate(app.config)
        click.echo(f"Applied migrations: {applied}" if applied else "Database is up to date.")

    @app.cli.command("backup-db")
    def backup_db():
        """Copy the SQLite database into backups/ (safe while the app runs)."""
        if app.config["DB_ENGINE"] != "sqlite":
            raise click.ClickException("This command is for SQLite. Use scripts/backup.ps1 for MySQL.")
        source = db.sqlite_connection(app.config)
        folder = Path(app.root_path).parent / "backups"
        folder.mkdir(exist_ok=True)
        target = folder / f"women_safety-{datetime.now():%Y%m%d-%H%M%S}.db"
        copy = sqlite3.connect(target)
        try:
            source.backup(copy)
        finally:
            copy.close()
            source.close()
        click.echo(f"Backup written to {target}")

    @app.cli.command("make-admin")
    @click.argument("email")
    def make_admin(email):
        """Give an existing account the admin role."""
        db.execute("UPDATE users SET role = 'admin' WHERE id = %s", (_user_id(email),))
        click.echo("That account is now an admin.")

    @app.cli.command("reset-link")
    @click.argument("email")
    def reset_link(email):
        """Print a one-time password reset link (for servers without email)."""
        token = accounts.create_reset_token(_user_id(email))
        with app.test_request_context():
            path = url_for("auth.reset_password", token=token)
        click.echo(app.config["APP_BASE_URL"] + path)
        click.echo(f"Works once and expires in {accounts.RESET_MINUTES} minutes.")

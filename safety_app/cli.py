"""Command line tools: flask --app app <command>."""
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

"""Registration, login, passwords and account deletion."""
from datetime import date

from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, session, url_for
from flask_limiter.util import get_remote_address

from . import accounts, db, demo, validators
from .mail import mail_configured, send_reset_email
from .security import hash_password, limiter, login_required, sign_in, verify_password

bp = Blueprint("auth", __name__)


def _login_key():
    return f"{get_remote_address()}:{request.form.get('email', '').strip().lower()}"


def _failed(response):
    return response.status_code != 302


def _first_error(*errors):
    return next((error for error in errors if error), None)


@bp.route("/register", methods=["GET", "POST"])
@limiter.limit("10 per hour", methods=["POST"])
def register():
    form = {key: request.form.get(key, "").strip() for key in ("name", "email", "phone", "birth_date")}
    form["email"] = form["email"].lower()

    if request.method == "GET":
        return render_template("register.html", form=form)

    password = request.form.get("password", "")
    born = validators.parse_birth_date(form["birth_date"])
    error = _first_error(
        validators.name_error(form["name"]),
        validators.email_error(form["email"]),
        "That email address is reserved for demos. Use your own." if demo.is_demo(form["email"]) else None,
        validators.phone_error(form["phone"]),
        None if born else "Enter your date of birth.",
        validators.password_error(password, request.form.get("confirm_password", "")),
    )

    if not error:
        too_young = validators.age_on(born, date.today()) < current_app.config["MIN_AGE"]
        # The date of birth is only checked, never stored.
        if too_young or session.get("age_blocked"):
            session["age_blocked"] = True
            error = "We can't create an account for you. If you are in danger, call 112."

    if not error:
        try:
            db.execute(
                "INSERT INTO users (name, email, phone, password) VALUES (%s, %s, %s, %s)",
                (form["name"], form["email"], form["phone"], hash_password(password)),
            )
        except db.IntegrityError:
            error = "That email is already registered. Log in instead."
        else:
            flash("Account created. Log in to continue.", "success")
            return redirect(url_for("auth.login"))

    flash(error, "error")
    return render_template("register.html", form=form), 400


@bp.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per 15 minutes", methods=["POST"], key_func=_login_key, deduct_when=_failed)
@limiter.limit("30 per 15 minutes", methods=["POST"], deduct_when=_failed)
def login():
    if request.method == "GET":
        if g.user:
            return redirect(url_for("main.dashboard"))
        if demo.enabled():
            demo.ensure_accounts()
        return render_template("login.html", email="")

    email = request.form.get("email", "").strip().lower()
    user = db.query_one("SELECT id, password FROM users WHERE email = %s", (email,))

    if demo.is_demo(email) and not demo.enabled():
        user = None
    if verify_password(user["password"] if user else None, request.form.get("password", "")):
        sign_in(user["id"], user["password"])
        return redirect(url_for("main.dashboard"))

    flash("Wrong email or password.", "error")
    return render_template("login.html", email=email), 401


@bp.route("/demo-login", methods=["POST"])
@limiter.limit("30 per 15 minutes")
def demo_login():
    role = request.form.get("role", "")
    if not demo.enabled() or role not in demo.ACCOUNTS:
        abort(404)
    demo.ensure_accounts()
    user = demo.account(role)
    sign_in(user["id"], user["password"])
    return redirect(url_for("admin.dashboard" if role == "admin" else "main.dashboard"))


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You're logged out.", "success")
    return redirect(url_for("auth.login"))


@bp.route("/change-password", methods=["GET", "POST"])
@login_required
@limiter.limit("10 per 15 minutes", methods=["POST"])
def change_password():
    if request.method == "GET":
        return render_template("change_password.html")
    if demo.is_demo(g.user["email"]):
        flash("The demo password can't be changed.", "error")
        return redirect(url_for("auth.change_password"))

    new_password = request.form.get("new_password", "")
    if not verify_password(g.user["password"], request.form.get("current_password", "")):
        flash("Your current password is wrong.", "error")
    elif error := validators.password_error(new_password, request.form.get("confirm_password", "")):
        flash(error, "error")
    else:
        password_hash = hash_password(new_password)
        db.execute("UPDATE users SET password = %s WHERE id = %s", (password_hash, g.user["id"]))
        sign_in(g.user["id"], password_hash)
        flash("Password changed. Other devices are logged out.", "success")
    return redirect(url_for("auth.change_password"))


@bp.route("/forgot-password", methods=["GET", "POST"])
@limiter.limit("5 per hour", methods=["POST"])
def forgot_password():
    available = mail_configured(current_app.config)
    if request.method == "GET" or not available:
        return render_template("forgot_password.html", available=available)

    email = request.form.get("email", "").strip().lower()
    user = db.query_one("SELECT id, email FROM users WHERE email = %s", (email,))
    if user and not demo.is_demo(user["email"]):
        token = accounts.create_reset_token(user["id"])
        link = current_app.config["APP_BASE_URL"] + url_for("auth.reset_password", token=token)
        send_reset_email(current_app.config, user["email"], link)
    # Same answer either way, so nobody can test which emails are registered.
    flash("If that email has an account, a reset link is on its way.", "success")
    return redirect(url_for("auth.forgot_password"))


@bp.route("/reset-password/<token>", methods=["GET", "POST"])
@limiter.limit("10 per hour", methods=["POST"])
def reset_password(token):
    if not accounts.token_is_valid(token):
        flash("That reset link has expired or was already used. Ask for a new one.", "error")
        return redirect(url_for("auth.forgot_password"))

    if request.method == "POST":
        password = request.form.get("new_password", "")
        error = validators.password_error(password, request.form.get("confirm_password", ""))
        if error:
            flash(error, "error")
        elif accounts.reset_password(token, hash_password(password)):
            session.clear()
            flash("Password changed. Log in with your new password.", "success")
            return redirect(url_for("auth.login"))
    return render_template("reset_password.html", token=token)


@bp.route("/account/delete", methods=["POST"])
@login_required
@limiter.limit("5 per hour")
def delete_account():
    if demo.is_demo(g.user["email"]):
        flash("Demo accounts can't be deleted.", "error")
        return redirect(url_for("main.profile"))
    if not verify_password(g.user["password"], request.form.get("password", "")):
        flash("Wrong password. Your account was not deleted.", "error")
        return redirect(url_for("main.profile"))

    if g.user["role"] == "admin":
        admins = db.query_one(
            "SELECT COUNT(*) AS total FROM users WHERE role = 'admin' AND email NOT LIKE %s",
            ("%" + demo.DOMAIN,),
        )
        if admins["total"] <= 1:
            flash("You are the only admin. Make another admin before deleting this account.", "error")
            return redirect(url_for("main.profile"))

    accounts.delete_account(g.user["id"])
    session.clear()
    flash("Your account and its data were deleted.", "success")
    return redirect(url_for("auth.login"))

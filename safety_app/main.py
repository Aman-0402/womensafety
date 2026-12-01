"""Pages for visitors and logged-in users."""
import json
from pathlib import Path

from flask import Blueprint, current_app, flash, g, jsonify, redirect, render_template, request, url_for

from . import db, validators
from .security import limiter, login_required

bp = Blueprint("main", __name__)

MAX_CONTACTS = 20
HISTORY_LIMIT = 100
PHOTO_CREDITS = json.loads(
    Path(__file__).with_name("photo_credits.json").read_text(encoding="utf-8")
)


def _contacts(user_id):
    return db.query_all(
        "SELECT id, contact_name, phone, relationship FROM emergency_contacts "
        "WHERE user_id = %s ORDER BY id",
        (user_id,),
    )


@bp.route("/")
def home():
    return render_template("index.html")


@bp.route("/privacy")
def privacy():
    return render_template("privacy.html")


@bp.route("/credits")
def credits():
    return render_template("credits.html", photos=PHOTO_CREDITS)


@bp.route("/sw.js")
@limiter.exempt
def service_worker():
    # Served from the root so it can cover every page.
    return current_app.send_static_file("sw.js")


@bp.route("/healthz")
@limiter.exempt
def health():
    try:
        db.query_one("SELECT 1 AS ok")
    except db.DatabaseError:
        return jsonify(status="unavailable"), 503
    return jsonify(status="ok")


@bp.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", contacts=_contacts(g.user["id"]))


@bp.route("/send-sos", methods=["POST"])
@login_required
@limiter.limit("30 per minute")
def send_sos():
    location = validators.parse_location(request.get_json(silent=True))
    if location is None:
        return jsonify(success=False, message="The location data was invalid."), 400

    db.execute(
        "INSERT INTO sos_alerts (user_id, latitude, longitude, accuracy, status) "
        "VALUES (%s, %s, %s, %s, 'Recorded')",
        (g.user["id"], *location),
    )
    return jsonify(
        success=True,
        message="Location saved. Nobody has been told yet: call or message someone now.",
    )


@bp.route("/contacts", methods=["GET", "POST"])
@login_required
def contacts():
    if request.method == "POST":
        name = request.form.get("contact_name", "").strip()
        phone = request.form.get("phone", "").strip()
        relationship = request.form.get("relationship", "")
        error = validators.name_error(name) or validators.phone_error(phone)
        if not error and relationship not in validators.RELATIONSHIPS:
            error = "Choose a relationship from the list."
        if not error and len(_contacts(g.user["id"])) >= MAX_CONTACTS:
            error = f"You can save up to {MAX_CONTACTS} contacts. Delete one first."

        if error:
            flash(error, "error")
        else:
            db.execute(
                "INSERT INTO emergency_contacts (user_id, contact_name, phone, relationship) "
                "VALUES (%s, %s, %s, %s)",
                (g.user["id"], name, phone, relationship),
            )
            flash("Contact added.", "success")
        return redirect(url_for("main.contacts"))

    return render_template(
        "contacts.html", contacts=_contacts(g.user["id"]), relationships=validators.RELATIONSHIPS
    )


@bp.route("/delete-contact/<int(max=2147483647):contact_id>", methods=["POST"])
@login_required
def delete_contact(contact_id):
    deleted = db.execute(
        "DELETE FROM emergency_contacts WHERE id = %s AND user_id = %s", (contact_id, g.user["id"])
    )
    if deleted:
        flash("Contact deleted.", "success")
    else:
        flash("That contact doesn't exist.", "error")
    return redirect(url_for("main.contacts"))


@bp.route("/safety")
@login_required
def safety():
    tips = db.query_all("SELECT id, title, description FROM safety_tips ORDER BY id DESC")
    return render_template("safety.html", tips=tips)


@bp.route("/alert-history")
@login_required
def alert_history():
    alerts = db.query_all(
        "SELECT id, latitude, longitude, accuracy, status, created_at FROM sos_alerts "
        "WHERE user_id = %s ORDER BY created_at DESC, id DESC LIMIT %s",
        (g.user["id"], HISTORY_LIMIT),
    )
    return render_template("alert_history.html", alerts=alerts, limit=HISTORY_LIMIT)


@bp.route("/delete-alert/<int(max=2147483647):alert_id>", methods=["POST"])
@login_required
def delete_alert(alert_id):
    deleted = db.execute(
        "DELETE FROM sos_alerts WHERE id = %s AND user_id = %s", (alert_id, g.user["id"])
    )
    if deleted:
        flash("Alert deleted.", "success")
    else:
        flash("That alert doesn't exist.", "error")
    return redirect(url_for("main.alert_history"))


@bp.route("/live-location")
@login_required
def live_location():
    return render_template("live_location.html")


@bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        error = validators.name_error(name) or validators.phone_error(phone)
        if error:
            flash(error, "error")
        else:
            db.execute(
                "UPDATE users SET name = %s, phone = %s WHERE id = %s", (name, phone, g.user["id"])
            )
            flash("Profile saved.", "success")
        return redirect(url_for("main.profile"))

    return render_template("profile.html")

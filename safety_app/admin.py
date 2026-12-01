"""Administrator pages."""
from flask import Blueprint, flash, redirect, render_template, request, url_for

from . import db
from .security import admin_required

bp = Blueprint("admin", __name__)

PAGE_SIZE = 25


def _page(name):
    return min(max(request.args.get(name, 1, type=int), 1), 100_000)


@bp.route("/admin/dashboard")
@admin_required
def dashboard():
    users_page, alerts_page = _page("users_page"), _page("alerts_page")
    with db.transaction() as cursor:
        cursor.execute(
            "SELECT (SELECT COUNT(*) FROM users) AS users, "
            "(SELECT COUNT(*) FROM emergency_contacts) AS contacts, "
            "(SELECT COUNT(*) FROM sos_alerts) AS alerts"
        )
        totals = cursor.fetchone()
        cursor.execute(
            "SELECT id, name, email, phone, role FROM users ORDER BY id DESC LIMIT %s OFFSET %s",
            (PAGE_SIZE, (users_page - 1) * PAGE_SIZE),
        )
        users = cursor.fetchall()
        cursor.execute(
            "SELECT s.id, u.name, u.phone, s.latitude, s.longitude, s.status, s.created_at "
            "FROM sos_alerts s JOIN users u ON s.user_id = u.id "
            "ORDER BY s.created_at DESC, s.id DESC LIMIT %s OFFSET %s",
            (PAGE_SIZE, (alerts_page - 1) * PAGE_SIZE),
        )
        alerts = cursor.fetchall()

    return render_template(
        "admin_dashboard.html",
        totals=totals,
        users=users,
        alerts=alerts,
        users_page=users_page,
        alerts_page=alerts_page,
        page_size=PAGE_SIZE,
    )


@bp.route("/admin/tips", methods=["GET", "POST"])
@admin_required
def tips():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        if not 1 <= len(title) <= 150 or not 1 <= len(description) <= 5000:
            flash("Add a title (up to 150 characters) and a description (up to 5000).", "error")
        else:
            db.execute(
                "INSERT INTO safety_tips (title, description) VALUES (%s, %s)", (title, description)
            )
            flash("Tip published.", "success")
        return redirect(url_for("admin.tips"))

    all_tips = db.query_all("SELECT id, title, description FROM safety_tips ORDER BY id DESC")
    return render_template("admin.html", tips=all_tips)


@bp.route("/delete-tip/<int(max=2147483647):tip_id>", methods=["POST"])
@admin_required
def delete_tip(tip_id):
    if db.execute("DELETE FROM safety_tips WHERE id = %s", (tip_id,)):
        flash("Tip deleted.", "success")
    else:
        flash("That tip doesn't exist.", "error")
    return redirect(url_for("admin.tips"))

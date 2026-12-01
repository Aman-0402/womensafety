from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
import mysql.connector
from flask_bcrypt import Bcrypt

app = Flask(__name__)

app.secret_key = "women_safety_secret_key"

bcrypt = Bcrypt(app)


# Database Connection
def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="Rudra@#12",
        database="women_safety"
    )


# Home Page
@app.route("/")
def home():
    return render_template("index.html")


# Registration Page
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        phone = request.form["phone"].strip()
        password = request.form["password"]
        confirm_password = request.form["confirm_password"]

        if password != confirm_password:
            flash("Passwords do not match!", "error")
            return redirect(url_for("register"))

        if len(password) < 8:
            flash("Password must be at least 8 characters!", "error")
            return redirect(url_for("register"))

        hashed_password = bcrypt.generate_password_hash(
            password
        ).decode("utf-8")

        db = None
        cursor = None

        try:
            db = get_db_connection()
            cursor = db.cursor()

            query = """
                INSERT INTO users
                (name, email, phone, password)
                VALUES (%s, %s, %s, %s)
            """

            values = (
                name,
                email,
                phone,
                hashed_password
            )

            cursor.execute(query, values)
            db.commit()

            flash("Registration Successful! Please Login.", "success")
            return redirect(url_for("register"))

        except mysql.connector.IntegrityError:
            flash("Email already registered!", "error")

        except mysql.connector.Error as e:
            flash("Database Error: " + str(e), "error")

        finally:
            if cursor:
                cursor.close()
            if db and db.is_connected():
                db.close()

    return render_template("register.html")

# Login System
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form["email"].strip().lower()
        password = request.form["password"]

        db = None
        cursor = None

        try:
            db = get_db_connection()
            cursor = db.cursor(dictionary=True)

            cursor.execute(
                "SELECT * FROM users WHERE email = %s",
                (email,)
            )

            user = cursor.fetchone()

            if user and bcrypt.check_password_hash(
                user["password"], password
            ):
                session["user_id"] = user["id"]

                return redirect(url_for("dashboard"))

            flash("Invalid Email or Password!", "error")

        except mysql.connector.Error as e:
            flash("Database Error: " + str(e), "error")

        finally:
            if cursor:
                cursor.close()
            if db and db.is_connected():
                db.close()

    return render_template("login.html")


# User Dashboard
@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        cursor.execute(
            "SELECT id, name, email, phone FROM users WHERE id = %s",
            (session["user_id"],)
        )

        user = cursor.fetchone()

        if not user:
            session.clear()
            return redirect(url_for("login"))

        return render_template("dashboard.html", user=user)

    except mysql.connector.Error as e:
        return "Database Error: " + str(e)

    finally:
        if cursor:
            cursor.close()
        if db and db.is_connected():
            db.close()


# Logout
@app.route("/logout")
def logout():

    session.clear()

    flash("You have logged out successfully!", "success")

    return redirect(url_for("login"))

@app.route("/change-password", methods=["GET", "POST"])
def change_password():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        current_password = request.form["current_password"]
        new_password = request.form["new_password"]
        confirm_password = request.form["confirm_password"]

        if len(new_password) < 8:
            flash("New password kam se kam 8 characters ka hona chahiye.")
            return redirect(url_for("change_password"))

        if new_password != confirm_password:
            flash("New passwords match nahi kar rahe.")
            return redirect(url_for("change_password"))

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "SELECT password FROM users WHERE id = %s",
            (session["user_id"],)
        )
        user = cursor.fetchone()

        if not user or not bcrypt.check_password_hash(
            user["password"], current_password
        ):
            flash("Current password galat hai.")
        else:
            hashed_password = bcrypt.generate_password_hash(
                new_password
            ).decode("utf-8")

            cursor.execute(
                "UPDATE users SET password = %s WHERE id = %s",
                (hashed_password, session["user_id"])
            )
            conn.commit()
            flash("Password successfully change ho gaya!")

        cursor.close()
        conn.close()

        return redirect(url_for("change_password"))

    return render_template("change_password.html")

# Emergency Contacts Page
@app.route("/contacts", methods=["GET", "POST"])
def contacts():

    if "user_id" not in session:
        return redirect(url_for("login"))

    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        # Add New Contact
        if request.method == "POST":

            contact_name = request.form.get(
                "contact_name", ""
            ).strip()

            phone = request.form.get(
                "phone", ""
            ).strip()

            relationship = request.form.get(
                "relationship", ""
            ).strip()

            if not contact_name or not phone or not relationship:
                flash("Please fill all contact details!", "error")

            elif not phone.isdigit() or len(phone) != 10:
                flash("Enter a valid 10 digit mobile number!", "error")

            else:
                cursor.execute(
                    """
                    INSERT INTO emergency_contacts
                    (user_id, contact_name, phone, relationship)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (
                        session["user_id"],
                        contact_name,
                        phone,
                        relationship
                    )
                )

                db.commit()

                flash("Emergency Contact Added Successfully!", "success")

            return redirect(url_for("contacts"))

        # Fetch only logged-in user's contacts
        cursor.execute(
            """
            SELECT id, contact_name, phone, relationship
            FROM emergency_contacts
            WHERE user_id = %s
            ORDER BY id DESC
            """,
            (session["user_id"],)
        )

        all_contacts = cursor.fetchall()

        return render_template(
            "contacts.html",
            contacts=all_contacts
        )

    except mysql.connector.Error as e:
        if db and db.is_connected():
            db.rollback()

        return "Database Error: " + str(e)

    finally:
        if cursor:
            cursor.close()

        if db and db.is_connected():
            db.close()


# Delete Emergency Contact
@app.route("/delete-contact/<int:contact_id>", methods=["POST"])
def delete_contact(contact_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor()

        cursor.execute(
            """
            DELETE FROM emergency_contacts
            WHERE id = %s AND user_id = %s
            """,
            (contact_id, session["user_id"])
        )

        db.commit()

        if cursor.rowcount > 0:
            flash("Contact Deleted Successfully!", "success")
        else:
            flash("Contact not found!", "error")

    except mysql.connector.Error as e:
        if db and db.is_connected():
            db.rollback()

        flash("Database Error: " + str(e), "error")

    finally:
        if cursor:
            cursor.close()

        if db and db.is_connected():
            db.close()

    return redirect(url_for("contacts"))

# SOS Emergency Alert Backend

@app.route("/send-sos", methods=["POST"])
def send_sos():

    # Check Login
    if "user_id" not in session:
        return jsonify({
            "success": False,
            "message": "Please login first!"
        }), 401

    data = request.get_json(silent=True) or {}

    try:
        latitude = float(data["latitude"])
        longitude = float(data["longitude"])
        accuracy = float(data.get("accuracy", 0))

        if not (-90 <= latitude <= 90):
            raise ValueError()

        if not (-180 <= longitude <= 180):
            raise ValueError()

        if accuracy < 0:
            raise ValueError()

    except (ValueError, TypeError, KeyError):
        return jsonify({
            "success": False,
            "message": "Invalid location details!"
        }), 400

    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor()

        query = """
            INSERT INTO sos_alerts
            (user_id, latitude, longitude, accuracy, status)
            VALUES (%s, %s, %s, %s, %s)
        """

        values = (
            session["user_id"],
            latitude,
            longitude,
            accuracy,
            "Recorded"
        )

        cursor.execute(query, values)
        db.commit()

        return jsonify({
            "success": True,
            "message": "SOS location successfully saved in database!"
        })

    except mysql.connector.Error as e:

        if db and db.is_connected():
            db.rollback()

        return jsonify({
            "success": False,
            "message": "Database Error: " + str(e)
        }), 500

    finally:
        if cursor:
            cursor.close()

        if db and db.is_connected():
            db.close()

# Admin Access Check
def is_admin():

    if "user_id" not in session:
        return False

    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor()

        cursor.execute(
            "SELECT role FROM users WHERE id = %s",
            (session["user_id"],)
        )

        result = cursor.fetchone()

        return result is not None and result[0] == "admin"

    finally:
        if cursor:
            cursor.close()

        if db and db.is_connected():
            db.close()


# Admin Safety Tips Page
@app.route("/admin/tips", methods=["GET", "POST"])
def admin_tips():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if not is_admin():
        return "Access Denied! Admin Only.", 403

    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        if request.method == "POST":

            title = request.form.get("title", "").strip()
            description = request.form.get(
                "description", ""
            ).strip()

            if not title or not description:
                flash("Please fill all fields!", "error")

            else:
                cursor.execute(
                    """
                    INSERT INTO safety_tips (title, description)
                    VALUES (%s, %s)
                    """,
                    (title, description)
                )

                db.commit()
                flash("Safety Tip Added Successfully!", "success")

            return redirect(url_for("admin_tips"))

        cursor.execute(
            "SELECT * FROM safety_tips ORDER BY id DESC"
        )

        tips = cursor.fetchall()

        return render_template("admin.html", tips=tips)

    except mysql.connector.Error as e:

        if db and db.is_connected():
            db.rollback()

        return "Database Error: " + str(e)

    finally:
        if cursor:
            cursor.close()

        if db and db.is_connected():
            db.close()


# Delete Safety Tip
@app.route("/delete-tip/<int:tip_id>", methods=["POST"])
def delete_tip(tip_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    if not is_admin():
        return "Access Denied! Admin Only.", 403

    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor()

        cursor.execute(
            "DELETE FROM safety_tips WHERE id = %s",
            (tip_id,)
        )

        db.commit()

        if cursor.rowcount > 0:
            flash("Safety Tip Deleted Successfully!", "success")
        else:
            flash("Safety Tip Not Found!", "error")

    except mysql.connector.Error as e:

        if db and db.is_connected():
            db.rollback()

        flash("Database Error: " + str(e), "error")

    finally:
        if cursor:
            cursor.close()

        if db and db.is_connected():
            db.close()

    return redirect(url_for("admin_tips"))


# User Safety Tips Page
@app.route("/safety")
def safety():

    if "user_id" not in session:
        return redirect(url_for("login"))

    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        cursor.execute(
            "SELECT * FROM safety_tips ORDER BY id DESC"
        )

        tips = cursor.fetchall()

        return render_template("safety.html", tips=tips)

    except mysql.connector.Error as e:
        return "Database Error: " + str(e)

    finally:
        if cursor:
            cursor.close()

        if db and db.is_connected():
            db.close()

# Admin Dashboard
@app.route("/admin/dashboard")
def admin_dashboard():

    # Check Admin Login
    if "user_id" not in session:
        return redirect(url_for("login"))

    if not is_admin():
        return "Access Denied! Admin Only.", 403

    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        # Total Registered Users
        cursor.execute(
            "SELECT COUNT(*) AS total FROM users"
        )
        total_users = cursor.fetchone()["total"]

        # Total Emergency Contacts
        cursor.execute(
            "SELECT COUNT(*) AS total FROM emergency_contacts"
        )
        total_contacts = cursor.fetchone()["total"]

        # Total SOS Alerts
        cursor.execute(
            "SELECT COUNT(*) AS total FROM sos_alerts"
        )
        total_alerts = cursor.fetchone()["total"]

        # Registered Users List
        cursor.execute(
            """
            SELECT id, name, email, phone, role
            FROM users
            ORDER BY id DESC
            """
        )
        users = cursor.fetchall()

        # SOS Alert History
        cursor.execute(
            """
            SELECT
                s.id,
                u.name,
                s.latitude,
                s.longitude,
                s.status,
                s.created_at
            FROM sos_alerts s
            JOIN users u ON s.user_id = u.id
            ORDER BY s.created_at DESC
            """
        )
        alerts = cursor.fetchall()

        return render_template(
            "admin_dashboard.html",
            total_users=total_users,
            total_contacts=total_contacts,
            total_alerts=total_alerts,
            users=users,
            alerts=alerts
        )

    except mysql.connector.Error as e:
        return "Database Error: " + str(e)

    finally:
        if cursor:
            cursor.close()

        if db and db.is_connected():
            db.close()


# SOS Alert History
@app.route("/alert-history")
def alert_history():

    if "user_id" not in session:
        return redirect(url_for("login"))

    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT id, latitude, longitude,
                   accuracy, status, created_at
            FROM sos_alerts
            WHERE user_id = %s
            ORDER BY created_at DESC
            """,
            (session["user_id"],)
        )

        alerts = cursor.fetchall()

        return render_template(
            "alert_history.html",
            alerts=alerts
        )

    except mysql.connector.Error as e:
        return "Database Error: " + str(e)

    finally:
        if cursor:
            cursor.close()

        if db and db.is_connected():
            db.close()

# Live Location Page
@app.route("/live-location")
def live_location():

    if "user_id" not in session:
        return redirect(url_for("login"))

    return render_template("live_location.html")

# User Profile Page
@app.route("/profile", methods=["GET", "POST"])
def profile():

    if "user_id" not in session:
        return redirect(url_for("login"))

    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        if request.method == "POST":

            name = request.form.get("name", "").strip()
            phone = request.form.get("phone", "").strip()

            if not name or not phone.isdigit() or len(phone) != 10:
                flash("Please enter valid profile details!", "error")

            else:
                cursor.execute(
                    """
                    UPDATE users
                    SET name = %s, phone = %s
                    WHERE id = %s
                    """,
                    (name, phone, session["user_id"])
                )

                db.commit()

                flash("Profile Updated Successfully!", "success")

            return redirect(url_for("profile"))

        cursor.execute(
            """
            SELECT id, name, email, phone
            FROM users
            WHERE id = %s
            """,
            (session["user_id"],)
        )

        user = cursor.fetchone()

        if not user:
            session.clear()
            return redirect(url_for("login"))

        return render_template("profile.html", user=user)

    except mysql.connector.Error as e:

        if db and db.is_connected():
            db.rollback()

        return "Database Error: " + str(e)

    finally:
        if cursor:
            cursor.close()

        if db and db.is_connected():
            db.close()

# Database Test
@app.route("/test-db")
def test_db():

    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor()

        cursor.execute("SHOW TABLES")
        tables = cursor.fetchall()

        return f"Database Connected! Tables: {tables}"

    except mysql.connector.Error as e:
        return f"Database Error: {e}"

    finally:
        if cursor:
            cursor.close()
        if db and db.is_connected():
            db.close()


if __name__ == "__main__":
    app.run(debug=True)
"""Employee Management System built with Flask and SQLite."""
import os
import re
import secrets
import sqlite3
from datetime import date, datetime
from functools import wraps

import click
from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATUSES = ("Present", "Absent", "Half Day", "Leave")

app = Flask(__name__)
app.config.update(
    DATABASE=os.path.join(BASE_DIR, "employees.db"),
    # Set the SECRET_KEY environment variable in production.
    SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
    SESSION_COOKIE_SAMESITE="Lax",
)


# ---------------- Database ----------------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    with app.open_resource("schema.sql") as f:
        get_db().executescript(f.read().decode("utf-8"))


@app.cli.command("init-db")
def init_db_command():
    """Create the database tables."""
    init_db()
    click.echo("Database is ready.")


@app.cli.command("create-admin")
@click.option("--name", prompt=True)
@click.option("--email", prompt=True)
@click.option("--password", prompt=True, hide_input=True,
              confirmation_prompt=True)
def create_admin_command(name, email, password):
    """Create an administrator account."""
    init_db()
    if len(password) < 8:
        raise click.ClickException("Password must be at least 8 characters.")
    try:
        get_db().execute(
            "INSERT INTO employees (name, email, password_hash, role) "
            "VALUES (?, ?, ?, 'admin')",
            (name.strip(), email.strip().lower(),
             generate_password_hash(password)))
        get_db().commit()
    except sqlite3.IntegrityError:
        raise click.ClickException("That email is already registered.")
    click.echo("Admin created.")


# ---------------- Security ----------------
def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return session["csrf_token"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def load_user_and_check_csrf():
    g.user = None
    if "user_id" in session:
        g.user = get_db().execute(
            "SELECT * FROM employees WHERE id = ? AND is_active = 1",
            (session["user_id"],)).fetchone()
    if request.method == "POST":
        sent = request.form.get("csrf_token", "")
        saved = session.get("csrf_token", "")
        if not saved or not secrets.compare_digest(sent.encode(),
                                                   saved.encode()):
            abort(400, "Invalid form token. Reload the page and try again.")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Please log in first.", "error")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if g.user["role"] != "admin":
            abort(403)
        return view(*args, **kwargs)
    return wrapped


# ---------------- Helpers ----------------
def get_employee_or_404(employee_id):
    row = get_db().execute("SELECT * FROM employees WHERE id = ?",
                           (employee_id,)).fetchone()
    if row is None:
        abort(404)
    return row


def profile_from_form():
    fields = ("name", "email", "phone", "department", "designation")
    return {f: request.form.get(f, "").strip() for f in fields}


def validate_profile(data):
    if not data["name"]:
        return "Name is required."
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", data["email"]):
        return "Enter a valid email address."
    if data["phone"] and not re.fullmatch(r"\+?[0-9 \-]{7,15}", data["phone"]):
        return "Enter a valid phone number."
    return None


def valid_date(text):
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        return None


# ---------------- Registration and login ----------------
@app.route("/")
def index():
    return redirect(url_for("dashboard" if g.user else "login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    data = {}
    if request.method == "POST":
        data = profile_from_form()
        data["email"] = data["email"].lower()
        password = request.form.get("password", "")
        error = validate_profile(data)
        if not error and len(password) < 8:
            error = "Password must be at least 8 characters."
        if not error and password != request.form.get("confirm_password"):
            error = "Passwords do not match."
        if not error:
            try:
                get_db().execute(
                    "INSERT INTO employees (name, email, phone, department, "
                    "designation, password_hash) VALUES (?, ?, ?, ?, ?, ?)",
                    (data["name"], data["email"], data["phone"],
                     data["department"], data["designation"],
                     generate_password_hash(password)))
                get_db().commit()
                flash("Registration successful. Please log in.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                error = "That email is already registered."
        flash(error, "error")
    return render_template("register.html", data=data)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = get_db().execute(
            "SELECT * FROM employees WHERE email = ? AND is_active = 1",
            (email,)).fetchone()
        if user and check_password_hash(user["password_hash"],
                                        request.form.get("password", "")):
            session.clear()
            session["user_id"] = user["id"]
            return redirect(url_for("dashboard"))
        flash("Wrong email or password.", "error")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------------- Dashboard and employee records ----------------
@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    today = date.today().isoformat()
    stats = today_record = None
    departments, summary = [], {}
    month = today[:7]
    if g.user["role"] == "admin":
        stats = db.execute(
            "SELECT COUNT(*) AS total, "
            "(SELECT COUNT(*) FROM attendance a JOIN employees e "
            " ON e.id = a.employee_id WHERE a.work_date = ? "
            " AND a.status IN ('Present', 'Half Day') "
            " AND e.is_active = 1) AS present "
            "FROM employees WHERE role = 'employee' AND is_active = 1",
            (today,)).fetchone()
        departments = db.execute(
            "SELECT COALESCE(NULLIF(department, ''), 'Unassigned') AS name, "
            "COUNT(*) AS total FROM employees "
            "WHERE role = 'employee' AND is_active = 1 "
            "GROUP BY 1 ORDER BY total DESC, name").fetchall()
    else:
        today_record = db.execute(
            "SELECT * FROM attendance WHERE employee_id = ? AND work_date = ?",
            (g.user["id"], today)).fetchone()
        summary = dict(db.execute(
            "SELECT status, COUNT(*) FROM attendance WHERE employee_id = ? "
            "AND substr(work_date, 1, 7) = ? GROUP BY status",
            (g.user["id"], month)).fetchall())
    return render_template("dashboard.html", stats=stats,
                           today_record=today_record,
                           departments=departments, summary=summary,
                           statuses=STATUSES)


@app.route("/employees")
@admin_required
def employees():
    query = request.args.get("q", "").strip()
    like = f"%{query}%"
    rows = get_db().execute(
        "SELECT * FROM employees WHERE role = 'employee' AND "
        "(name LIKE ? OR email LIKE ? OR department LIKE ? "
        "OR designation LIKE ?) ORDER BY name",
        (like, like, like, like)).fetchall()
    return render_template("employees.html", employees=rows, query=query)


@app.route("/employees/<int:employee_id>/edit", methods=["GET", "POST"])
@login_required
def edit_employee(employee_id):
    is_admin = g.user["role"] == "admin"
    if not is_admin and g.user["id"] != employee_id:
        abort(403)
    employee = get_employee_or_404(employee_id)
    data = dict(employee)
    if request.method == "POST":
        data.update(profile_from_form())
        data["email"] = data["email"].lower()
        # Only an admin may change job details or account status.
        if not is_admin:
            data["department"] = employee["department"]
            data["designation"] = employee["designation"]
        elif employee["role"] == "employee":
            data["is_active"] = 1 if request.form.get("is_active") else 0
        error = validate_profile(data)
        if not error:
            try:
                get_db().execute(
                    "UPDATE employees SET name = ?, email = ?, phone = ?, "
                    "department = ?, designation = ?, is_active = ? "
                    "WHERE id = ?",
                    (data["name"], data["email"], data["phone"],
                     data["department"], data["designation"],
                     data["is_active"], employee_id))
                get_db().commit()
                flash("Record updated.", "success")
                return redirect(url_for("employees" if is_admin
                                        else "dashboard"))
            except sqlite3.IntegrityError:
                error = "That email is already registered."
        flash(error, "error")
    return render_template("edit_employee.html", data=data,
                           employee=employee)


# ---------------- Attendance ----------------
@app.route("/attendance")
@login_required
def attendance():
    db = get_db()
    month = request.args.get("month") or date.today().strftime("%Y-%m")
    sql = ("SELECT a.*, e.name FROM attendance a "
           "JOIN employees e ON e.id = a.employee_id "
           "WHERE substr(a.work_date, 1, 7) = ?")
    params = [month]
    staff = []
    if g.user["role"] == "admin":
        staff = db.execute(
            "SELECT id, name FROM employees WHERE role = 'employee' "
            "AND is_active = 1 ORDER BY name").fetchall()
    else:
        sql += " AND a.employee_id = ?"
        params.append(g.user["id"])
    records = db.execute(sql + " ORDER BY a.work_date DESC, e.name",
                         params).fetchall()
    return render_template("attendance.html", records=records, staff=staff,
                           month=month, statuses=STATUSES,
                           today=date.today().isoformat())


@app.route("/attendance/check-in", methods=["POST"])
@login_required
def check_in():
    if g.user["role"] != "employee":
        abort(403)
    try:
        get_db().execute(
            "INSERT INTO attendance (employee_id, work_date, status, check_in)"
            " VALUES (?, ?, 'Present', ?)",
            (g.user["id"], date.today().isoformat(),
             datetime.now().strftime("%H:%M")))
        get_db().commit()
        flash("Checked in.", "success")
    except sqlite3.IntegrityError:
        flash("Attendance for today is already recorded.", "error")
    return redirect(url_for("dashboard"))


@app.route("/attendance/check-out", methods=["POST"])
@login_required
def check_out():
    cursor = get_db().execute(
        "UPDATE attendance SET check_out = ? WHERE employee_id = ? "
        "AND work_date = ? AND check_in IS NOT NULL AND check_out IS NULL",
        (datetime.now().strftime("%H:%M"), g.user["id"],
         date.today().isoformat()))
    get_db().commit()
    if cursor.rowcount:
        flash("Checked out.", "success")
    else:
        flash("Nothing to check out.", "error")
    return redirect(url_for("dashboard"))


@app.route("/attendance/mark", methods=["POST"])
@admin_required
def mark_attendance():
    employee_id = request.form.get("employee_id", type=int)
    work_date = valid_date(request.form.get("work_date", ""))
    status = request.form.get("status")
    employee = get_employee_or_404(employee_id)
    if (employee["role"] != "employee" or not work_date
            or work_date > date.today() or status not in STATUSES):
        flash("Choose an employee, a date up to today and a status.", "error")
        return redirect(url_for("attendance"))
    get_db().execute(
        "INSERT INTO attendance (employee_id, work_date, status) "
        "VALUES (?, ?, ?) ON CONFLICT (employee_id, work_date) "
        "DO UPDATE SET status = excluded.status",
        (employee_id, work_date.isoformat(), status))
    get_db().commit()
    flash("Attendance saved.", "success")
    return redirect(url_for("attendance",
                            month=work_date.strftime("%Y-%m")))


# ---------------- Salary ----------------
@app.route("/salary", methods=["GET", "POST"])
@login_required
def salary():
    db = get_db()
    is_admin = g.user["role"] == "admin"
    if request.method == "POST":
        if not is_admin:
            abort(403)
        employee_id = request.form.get("employee_id", type=int)
        employee = get_employee_or_404(employee_id)
        month = request.form.get("month", "")
        basic = request.form.get("basic", type=int)
        allowances = request.form.get("allowances", type=int)
        deductions = request.form.get("deductions", type=int)
        amounts = (basic, allowances, deductions)
        if (employee["role"] != "employee"
                or not valid_date(month + "-01")
                or any(a is None or not 0 <= a <= 100_000_000
                       for a in amounts)
                or deductions > basic + allowances):
            flash("Check the month and amounts. Deductions cannot be more "
                  "than earnings.", "error")
        else:
            db.execute(
                "INSERT INTO salaries (employee_id, month, basic, "
                "allowances, deductions) VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT (employee_id, month) DO UPDATE SET "
                "basic = excluded.basic, allowances = excluded.allowances, "
                "deductions = excluded.deductions",
                (employee_id, month, *amounts))
            db.commit()
            flash("Salary record saved.", "success")
        return redirect(url_for("salary"))

    sql = ("SELECT s.*, e.name, s.basic + s.allowances - s.deductions AS net "
           "FROM salaries s JOIN employees e ON e.id = s.employee_id")
    params, staff = [], []
    if is_admin:
        staff = db.execute(
            "SELECT id, name FROM employees WHERE role = 'employee' "
            "AND is_active = 1 ORDER BY name").fetchall()
    else:
        sql += " WHERE s.employee_id = ?"
        params.append(g.user["id"])
    records = db.execute(sql + " ORDER BY s.month DESC, e.name",
                         params).fetchall()
    return render_template("salary.html", records=records, staff=staff)


if __name__ == "__main__":
    with app.app_context():
        init_db()
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")

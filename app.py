"""Secure Personal Expense Analyzer with GenAI Insights - local version.

Maps the AWS architecture in the report to a local stack:
  API Gateway POST /expense  -> Flask route POST /expense
  Lambda ExpenseProcessor    -> save_expense()
  Amazon S3 expenses/*.json  -> storage/expenses/*.json (raw copy) + SQLite
  Glue expense_db + Athena   -> SQLite table `expenses` + /api/analytics
  Lambda expense-analyzer-ml -> ml_engine.py (/api/ml)
  GenAI / Bedrock logic      -> genai_insights.py (/api/insights)
  IAM roles                  -> login, hashed passwords, user/admin roles, audit log
"""
import datetime
import json
import os
import re
import secrets
from functools import wraps

from flask import Flask, jsonify, redirect, request, send_from_directory, session
from werkzeug.security import check_password_hash, generate_password_hash

import database as db
import genai_insights
import ml_engine

app = Flask(__name__, static_folder="frontend", static_url_path="")
RAW_DIR = os.path.join(db.BASE_DIR, "storage", "expenses")
CATEGORIES = {"food", "travel", "shopping", "health", "bills", "education", "entertainment", "other"}
PAYMENTS = {"Cash", "UPI", "Card"}


def secret_key():
    """Secret key for signing session cookies, kept in a local file (not pushed to GitHub)."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    path = os.path.join(db.BASE_DIR, ".secret_key")
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_hex(32))
    with open(path) as f:
        return f.read().strip()


app.config.update(SECRET_KEY=secret_key(), SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SAMESITE="Lax",
                  PERMANENT_SESSION_LIFETIME=datetime.timedelta(hours=2))


# ---------- authentication ----------
def current_user():
    uid = session.get("user_id")
    rows = db.query("SELECT id, name, email, role FROM users WHERE id = ?", (uid,)) if uid else []
    return rows[0] if rows else None


def login_required(api=True):
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            if not current_user():
                return (jsonify({"errors": ["Please log in"]}), 401) if api else redirect("/login")
            return fn(*a, **kw)
        return wrapper
    return deco


def user_expenses():
    """Admins see every record; users see only their own (role-based access control)."""
    u = current_user()
    if u["role"] == "admin":
        return db.query("""SELECT e.*, u.name AS owner FROM expenses e
                           LEFT JOIN users u ON u.id = e.user_id ORDER BY date DESC, e.created_at DESC""")
    return db.query("SELECT * FROM expenses WHERE user_id = ? ORDER BY date DESC, created_at DESC", (u["id"],))


def scope():
    u = current_user()
    return ("", ()) if u["role"] == "admin" else ("WHERE user_id = ?", (u["id"],))


@app.post("/api/register")
def register():
    d = request.get_json(silent=True) or {}
    name, email, pwd = d.get("name", "").strip(), d.get("email", "").strip().lower(), d.get("password", "")
    errors = []
    if len(name) < 2:
        errors.append("Enter your name")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        errors.append("Enter a valid email address")
    if len(pwd) < 6:
        errors.append("Password must be at least 6 characters")
    if not errors and db.query("SELECT 1 FROM users WHERE email = ?", (email,)):
        errors.append("An account with this email already exists")
    if errors:
        return jsonify({"errors": errors}), 400
    db.execute("INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
               (name, email, generate_password_hash(pwd)))
    uid = db.query("SELECT id FROM users WHERE email = ?", (email,))[0]["id"]
    db.log(uid, "register")
    session.clear()
    session["user_id"] = uid
    session.permanent = True
    return jsonify("Account created")


@app.post("/api/login")
def login():
    d = request.get_json(silent=True) or {}
    email = d.get("email", "").strip().lower()
    rows = db.query("SELECT * FROM users WHERE email = ?", (email,))
    if not rows or not check_password_hash(rows[0]["password_hash"], d.get("password", "")):
        db.log(None, "login_failed", email)
        return jsonify({"errors": ["Incorrect email or password"]}), 401
    session.clear()
    session["user_id"] = rows[0]["id"]
    session.permanent = True
    db.log(rows[0]["id"], "login")
    return jsonify("Logged in")


@app.post("/api/logout")
def logout():
    if session.get("user_id"):
        db.log(session["user_id"], "logout")
    session.clear()
    return jsonify("Logged out")


@app.get("/api/me")
@login_required()
def me():
    return jsonify(current_user())


# ---------- pages ----------
@app.get("/")
def home():
    return send_from_directory("frontend", "home.html")


@app.get("/login")
def login_page():
    # always show the form; logging in replaces any existing session
    return send_from_directory("frontend", "login.html")


@app.get("/register")
def register_page():
    # always show the form; creating an account logs out the previous user
    return send_from_directory("frontend", "register.html")


@app.get("/logout")
def logout_page():
    if session.get("user_id"):
        db.log(session["user_id"], "logout")
    session.clear()
    return redirect("/login")


@app.after_request
def no_cache(resp):
    # stop the browser showing an old logged-in page from its cache
    if resp.mimetype in ("text/html", "application/json"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


@app.get("/dashboard")
@login_required(api=False)
def dashboard():
    return send_from_directory("frontend", "dashboard.html")


# ---------- expenses ----------
def validate(data):
    errors = []
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(data.get("date", ""))):
        errors.append("date must be YYYY-MM-DD")
    if str(data.get("category", "")).lower() not in CATEGORIES:
        errors.append(f"category must be one of {sorted(CATEGORIES)}")
    try:
        if float(data.get("amount", 0)) <= 0:
            errors.append("amount must be greater than 0")
    except (TypeError, ValueError):
        errors.append("amount must be a number")
    if data.get("payment_method") not in PAYMENTS:
        errors.append(f"payment_method must be one of {sorted(PAYMENTS)}")
    return errors


@app.post("/expense")          # same path as the API Gateway endpoint
@app.post("/api/expenses")
@login_required()
def save_expense():
    data = request.get_json(silent=True) or {}
    errors = validate(data)
    if errors:
        return jsonify({"errors": errors}), 400
    record = {
        "expense_id": data.get("expense_id") or db.next_expense_id(),
        "date": data["date"],
        "category": data["category"].lower(),
        "subcategory": data.get("subcategory", ""),
        "amount": float(data["amount"]),
        "payment_method": data["payment_method"],
        "city": data.get("city", ""),
        "note": data.get("note", ""),
    }
    if db.query("SELECT 1 FROM expenses WHERE expense_id = ?", (record["expense_id"],)):
        return jsonify({"errors": [f"{record['expense_id']} already exists"]}), 409
    uid = current_user()["id"]
    cols = db.COLUMNS + ["user_id"]
    db.execute(f"INSERT INTO expenses ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
               tuple(record[c] for c in db.COLUMNS) + (uid,))
    db.log(uid, "add_expense", record["expense_id"])
    # raw JSON copy, like the Lambda writing expenses/<timestamp>.json to S3
    os.makedirs(RAW_DIR, exist_ok=True)
    stamp = str(datetime.datetime.now()).replace(":", "-")
    with open(os.path.join(RAW_DIR, f"{stamp}.json"), "w") as f:
        json.dump({**record, "user_id": uid}, f)
    return jsonify("Expense saved successfully"), 200


@app.get("/api/expenses")
@login_required()
def list_expenses():
    return jsonify(user_expenses())


@app.delete("/api/expenses/<expense_id>")
@login_required()
def delete_expense(expense_id):
    u = current_user()
    if u["role"] == "admin":
        n = db.execute("DELETE FROM expenses WHERE expense_id = ?", (expense_id,))
    else:
        n = db.execute("DELETE FROM expenses WHERE expense_id = ? AND user_id = ?", (expense_id, u["id"]))
    if not n:
        return jsonify({"errors": ["Expense not found"]}), 404
    db.log(u["id"], "delete_expense", expense_id)
    return jsonify("Expense deleted")


@app.get("/api/analytics")
@login_required()
def analytics():
    """Equivalent of the Athena queries in aws/athena_queries.sql."""
    w, p = scope()
    q = lambda sql: db.query(sql.format(w=w), p)
    return jsonify({
        "summary": q("""SELECT COUNT(*) AS total_records, COALESCE(SUM(amount),0) AS total_expense,
                        COALESCE(MAX(amount),0) AS max_expense, COALESCE(MIN(amount),0) AS min_expense,
                        COALESCE(ROUND(AVG(amount),2),0) AS average_expense FROM expenses {w}""")[0],
        "monthly": q("""SELECT substr(date,1,7) AS month, SUM(amount) AS total_expense
                        FROM expenses {w} GROUP BY month ORDER BY month"""),
        "category": q("SELECT category, SUM(amount) AS total FROM expenses {w} GROUP BY category ORDER BY total DESC"),
        "top_categories": q("""SELECT category, SUM(amount) AS total FROM expenses {w}
                               GROUP BY category ORDER BY total DESC LIMIT 5"""),
        "city": q("SELECT city, SUM(amount) AS total FROM expenses {w} GROUP BY city ORDER BY total DESC"),
        "payment": q("""SELECT payment_method, COUNT(*) AS usage_count, SUM(amount) AS total
                        FROM expenses {w} GROUP BY payment_method ORDER BY usage_count DESC"""),
        "daily": q("SELECT date, SUM(amount) AS total FROM expenses {w} GROUP BY date ORDER BY date"),
    })


@app.get("/api/ml")
@login_required()
def ml():
    return jsonify(ml_engine.run(user_expenses()))


@app.get("/api/insights")
@login_required()
def insights():
    exp = user_expenses()
    return jsonify(genai_insights.generate(exp, ml_engine.run(exp)))


db.init_db()

if __name__ == "__main__":
    app.run(debug=True, port=5000)

"""SQLite database layer (replaces Amazon S3 + AWS Glue table expense_db.expense_tableexpenses)."""
import csv
import os
import sqlite3

from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "expense.db")
SEED_CSV = os.path.join(BASE_DIR, "data", "expenses.csv")

COLUMNS = ["expense_id", "date", "category", "subcategory",
           "amount", "payment_method", "city", "note"]

# Default accounts created on first run (change the passwords after logging in)
DEMO_USERS = [
    ("Demo User", "demo@expense.com", "demo123", "user"),
    ("Administrator", "admin@expense.com", "admin123", "admin"),
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
    created_at    TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS expenses (
    expense_id     TEXT PRIMARY KEY,
    user_id        INTEGER REFERENCES users(id) ON DELETE CASCADE,
    date           TEXT NOT NULL,
    category       TEXT NOT NULL,
    subcategory    TEXT,
    amount         REAL NOT NULL CHECK (amount > 0),
    payment_method TEXT NOT NULL,
    city           TEXT,
    note           TEXT,
    created_at     TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS audit_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER,
    action     TEXT NOT NULL,
    detail     TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create tables, default users and load the report's dataset on first run."""
    with get_conn() as conn:
        conn.executescript(SCHEMA)
        # upgrade an older expense.db that has no user_id column
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(expenses)")]
        if "user_id" not in cols:
            conn.execute("ALTER TABLE expenses ADD COLUMN user_id INTEGER REFERENCES users(id)")

        for name, email, pwd, role in DEMO_USERS:
            conn.execute("INSERT OR IGNORE INTO users (name, email, password_hash, role) "
                         "VALUES (?, ?, ?, ?)", (name, email, generate_password_hash(pwd), role))
        demo_id = conn.execute("SELECT id FROM users WHERE email = ?",
                               (DEMO_USERS[0][1],)).fetchone()["id"]

        if conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0] == 0:
            with open(SEED_CSV, newline="", encoding="utf-8") as f:
                rows = [{**r, "amount": float(r["amount"]), "user_id": demo_id}
                        for r in csv.DictReader(f)]
            cols = COLUMNS + ["user_id"]
            conn.executemany(
                f"INSERT INTO expenses ({','.join(cols)}) "
                f"VALUES ({','.join(':' + c for c in cols)})", rows)
        conn.execute("UPDATE expenses SET user_id = ? WHERE user_id IS NULL", (demo_id,))


def query(sql, params=()):
    with get_conn() as conn:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


def execute(sql, params=()):
    with get_conn() as conn:
        return conn.execute(sql, params).rowcount


def log(user_id, action, detail=""):
    execute("INSERT INTO audit_log (user_id, action, detail) VALUES (?, ?, ?)",
            (user_id, action, detail))


def next_expense_id():
    rows = query("SELECT expense_id FROM expenses WHERE expense_id LIKE 'EXP%'")
    nums = [int(r["expense_id"][3:]) for r in rows if r["expense_id"][3:].isdigit()]
    return f"EXP{(max(nums) + 1 if nums else 1):03d}"

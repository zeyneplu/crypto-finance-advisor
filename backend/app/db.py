"""SQLite access: one connection per request, schema created on startup."""
import sqlite3
from pathlib import Path

from flask import Flask, current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS expenses (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    description  TEXT    NOT NULL,
    amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
    category     TEXT,
    -- 'user' when a person chose the category, 'auto' when the categoriser did.
    category_source TEXT CHECK (category_source IN ('user', 'auto')),
    date         TEXT    NOT NULL,
    created_at   TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
CREATE INDEX IF NOT EXISTS idx_expenses_date ON expenses (date);
"""


def _connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = _connect(current_app.config["DATABASE_PATH"])
    return g.db


def _close_db(_exc=None) -> None:
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def _upgrade(conn: sqlite3.Connection) -> None:
    """Bring a database created by an earlier version up to the current schema."""
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(expenses)")}
    if "category_source" not in columns:
        # Step 2 databases: every existing category was typed in by a person.
        conn.execute(
            "ALTER TABLE expenses ADD COLUMN category_source TEXT "
            "CHECK (category_source IN ('user', 'auto'))"
        )
        conn.execute("UPDATE expenses SET category_source = 'user' WHERE category IS NOT NULL")
        conn.commit()


def init_app(app: Flask) -> None:
    path = app.config["DATABASE_PATH"]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = _connect(path)
    try:
        conn.executescript(SCHEMA)
        _upgrade(conn)
    finally:
        conn.close()
    app.teardown_appcontext(_close_db)

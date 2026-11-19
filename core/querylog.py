"""
Query logging to SQLite.

The database lives in LOG_DIR (default: logs/). On Railway, mount a volume
at that path or the log is wiped on every deploy.
"""

import os
import sqlite3
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _db_path():
    log_dir = os.environ.get("LOG_DIR", os.path.join(BASE_DIR, "logs"))
    os.makedirs(log_dir, exist_ok=True)
    return os.path.join(log_dir, "queries.db")


def _connect():
    conn = sqlite3.connect(_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute(
        """CREATE TABLE IF NOT EXISTS queries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL,
            email TEXT,
            kind TEXT NOT NULL,      -- search | pdf | login | login_failed | engine
            query TEXT,
            n_results INTEGER
        )"""
    )
    return conn


def log(kind, query="", email=None, n_results=None):
    try:
        with _connect() as conn:
            conn.execute(
                "INSERT INTO queries (ts, email, kind, query, n_results) VALUES (?, ?, ?, ?, ?)",
                (datetime.now(timezone.utc).isoformat(timespec="seconds"), email, kind, query[:500], n_results),
            )
    except sqlite3.Error as e:
        # Logging must never break a search.
        print(f"[querylog] {e}")


def recent(limit=500):
    with _connect() as conn:
        return [dict(r) for r in conn.execute(
            "SELECT * FROM queries ORDER BY id DESC LIMIT ?", (limit,)
        )]


def summary():
    with _connect() as conn:
        total = conn.execute("SELECT COUNT(*) FROM queries WHERE kind='search'").fetchone()[0]
        users = conn.execute("SELECT COUNT(DISTINCT email) FROM queries WHERE kind='search'").fetchone()[0]
        empty = conn.execute(
            "SELECT COUNT(*) FROM queries WHERE kind='search' AND n_results=0"
        ).fetchone()[0]
        top = [dict(r) for r in conn.execute(
            """SELECT lower(query) AS query, COUNT(*) AS n FROM queries
               WHERE kind='search' GROUP BY lower(query) ORDER BY n DESC LIMIT 10"""
        )]
    return {"searches": total, "users": users, "no_results": empty, "top": top}

"""
Query logging to SQLite.

The database lives in LOG_DIR (default: logs/). On Railway, mount a volume
at that path or the log is wiped on every deploy. On hosts with no writable
disk (Cloudflare Workers) nothing is stored and the admin page says so.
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


_STORED = None


def stored():
    """True if this host can keep the log (False on hosts with no writable disk)."""
    global _STORED
    if _STORED is None:
        try:
            _connect().close()
            _STORED = True
        except (sqlite3.Error, OSError, ImportError):
            _STORED = False
    return _STORED


def log(kind, query="", email=None, n_results=None):
    try:
        with _connect() as conn:
            conn.execute(
                "INSERT INTO queries (ts, email, kind, query, n_results) VALUES (?, ?, ?, ?, ?)",
                (datetime.now(timezone.utc).isoformat(timespec="seconds"), email, kind, query[:500], n_results),
            )
    except (sqlite3.Error, OSError, ImportError) as e:
        # Logging must never break a search (some hosts have no writable disk).
        print(f"[querylog] {e}")


def recent(limit=500):
    try:
        with _connect() as conn:
            return [dict(r) for r in conn.execute(
                "SELECT * FROM queries ORDER BY id DESC LIMIT ?", (limit,)
            )]
    except (sqlite3.Error, OSError, ImportError) as e:
        print(f"[querylog] {e}")
        return []


def summary():
    try:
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
    except (sqlite3.Error, OSError, ImportError) as e:
        # No writable disk on this host (for example Cloudflare Workers): nothing is stored.
        print(f"[querylog] {e}")
        return {"searches": 0, "users": 0, "no_results": 0, "top": [], "stored": False}
    return {"searches": total, "users": users, "no_results": empty, "top": top, "stored": True}

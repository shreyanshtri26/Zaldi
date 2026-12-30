"""SQLite connection handling and first-run initialisation."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from zaldi import config, stores
from zaldi.db import pg

SCHEMA_FILE = Path(__file__).with_name("schema.sql")

# Columns added after the first release: (table, column, definition).
try:  # the exception to catch for "this row breaks a rule" on either database
    from psycopg import errors as _pg_errors

    IntegrityErrors = (sqlite3.IntegrityError, _pg_errors.IntegrityError)
except ImportError:  # SQLite-only install
    IntegrityErrors = (sqlite3.IntegrityError,)

MIGRATIONS = [("products", "image_url", "TEXT"), ("orders", "tracking", "TEXT"), ("chat_logs", "steps", "TEXT"),
              ("chat_logs", "latency_ms", "INTEGER"), ("chat_logs", "input_tokens", "INTEGER"), ("chat_logs", "output_tokens", "INTEGER"),
              ("chat_logs", "cost_usd", "REAL"), ("chat_logs", "model", "TEXT"), ("chat_logs", "variant", "TEXT"), ("chat_logs", "checked", "TEXT"),
              ("admin_users", "auth_version", "INTEGER NOT NULL DEFAULT 0"), ("admin_users", "reset_nonce", "TEXT"), ("admin_users", "totp_secret", "TEXT"),
              ("admin_users", "totp_enabled", "INTEGER NOT NULL DEFAULT 0"), ("admin_users", "totp_last_step", "INTEGER NOT NULL DEFAULT 0"),
              ("admin_users", "recovery_codes", "TEXT")]


@contextmanager
def connect(readonly: bool = False, store: str | None = None) -> Iterator[sqlite3.Connection]:
    """Yield a connection that commits on success and always closes.

    (sqlite3's own ``with`` never closes the connection, which locks the file on Windows.)
    """
    if pg.enabled():
        with pg.connect(store, readonly) as pg_conn:
            yield pg_conn
        return
    path = stores.db_path(store)
    if readonly:
        conn = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(path, timeout=30)  # several gunicorn workers share this file
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _migrate(conn: sqlite3.Connection) -> None:
    """Add columns that older databases are missing (CREATE TABLE IF NOT EXISTS never alters a table)."""
    for table, column, definition in MIGRATIONS:
        existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
        if column not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def init_db(seed: bool = True) -> None:
    if pg.enabled():
        pg.init_schema(stores.slug())
        if seed:
            from zaldi.db.seed import seed_if_empty

            with connect() as conn:
                conn.execute("SELECT pg_advisory_xact_lock(?)", (7_070_707,))  # one worker seeds; the others then find the tables full
                seed_if_empty(conn)
        return
    """Create tables, migrate older databases, and seed from ``data/seed`` when empty."""
    from zaldi.db.seed import seed_if_empty

    stores.db_path().parent.mkdir(parents=True, exist_ok=True)
    with connect() as conn:
        conn.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))
        # Workers boot together: the write lock makes the second one wait, then find the tables already seeded.
        conn.execute("BEGIN IMMEDIATE")
        _migrate(conn)
        if seed:
            seed_if_empty(conn)

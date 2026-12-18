"""The only writable storage: a small SQLite file at STATE_DB_PATH (/state/desk.sqlite3 on Railway).

It holds expiring UI sessions, follow-up slots, retry deduplication and model budget counters, never claims data, answers or credentials.
The supplied claims database and the evidence index stay read-only and are never placed here.
"""
from __future__ import annotations

import sqlite3
import threading

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS dialogue (k TEXT PRIMARY KEY, exp REAL, slots TEXT);
CREATE TABLE IF NOT EXISTS sessions (k TEXT PRIMARY KEY, principal TEXT NOT NULL, role TEXT NOT NULL, guest INTEGER NOT NULL,
                                     csrf_hash TEXT NOT NULL, created REAL NOT NULL, seen REAL NOT NULL);
CREATE TABLE IF NOT EXISTS dedup (k TEXT PRIMARY KEY, exp REAL, body TEXT);
CREATE TABLE IF NOT EXISTS llm_daily (day TEXT PRIMARY KEY, calls INTEGER NOT NULL DEFAULT 0, tokens INTEGER NOT NULL DEFAULT 0,
                                      usd REAL NOT NULL DEFAULT 0, fallbacks INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS llm_rate (k TEXT NOT NULL, ts REAL NOT NULL);
CREATE INDEX IF NOT EXISTS llm_rate_k ON llm_rate (k, ts);
"""
_init_lock = threading.Lock()
_ready: bool | None = None


def connect() -> sqlite3.Connection | None:
    """A connection with the schema in place, or None when the state file cannot be written (callers fail closed)."""
    global _ready
    if _ready is False:
        return None
    try:
        path = config.state_db_path()
        if path.resolve() == config.db_path().resolve() or config.data_dir() in path.resolve().parents:
            raise RuntimeError("state must live outside the claims data")
        path.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(path, timeout=3, isolation_level=None)
        con.execute("PRAGMA busy_timeout=3000")
        if not _ready:
            with _init_lock:
                con.execute("PRAGMA journal_mode=WAL")
                con.executescript(SCHEMA)
                _ready = True
        return con
    except Exception:  # noqa: BLE001
        _ready = False
        return None


def reset_for_tests() -> None:
    global _ready
    _ready = None

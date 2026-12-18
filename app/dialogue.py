"""Follow-up memory: the last claim, policy and garage a conversation referred to, nothing else.

Keyed by environment + principal + role + conversation id (+ UI session for browser requests). A null
conversation id is stateless. Entries expire after 15 minutes. A claim the caller was refused is never stored.
State lives in SQLite at STATE_DB_PATH when writable, otherwise in process memory.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import time
from pathlib import Path

from . import config

TTL_S = 15 * 60
_mem: dict[str, tuple[float, dict]] = {}
_lock = threading.Lock()
_db_ok: bool | None = None


def _key(principal_id: str, role: str, conversation_id: str, session: str = "") -> str:
    env = os.environ.get("RAILWAY_ENVIRONMENT_NAME", "local")
    return hashlib.sha256(f"{env}|{principal_id}|{role}|{conversation_id}|{session}".encode()).hexdigest()


def _db() -> sqlite3.Connection | None:
    global _db_ok
    if _db_ok is False:
        return None
    try:
        path: Path = config.state_db_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(path, timeout=2)
        con.execute("CREATE TABLE IF NOT EXISTS dialogue (k TEXT PRIMARY KEY, exp REAL, slots TEXT)")
        _db_ok = True
        return con
    except Exception:  # noqa: BLE001 - fall back to memory
        _db_ok = False
        return None


def get(principal_id: str, role: str, conversation_id: str | None, session: str = "") -> dict:
    if not conversation_id:
        return {}
    k = _key(principal_id, role, conversation_id, session)
    now = time.time()
    con = _db()
    if con:
        with con:
            con.execute("DELETE FROM dialogue WHERE exp < ?", (now,))
            row = con.execute("SELECT slots FROM dialogue WHERE k = ?", (k,)).fetchone()
        con.close()
        return json.loads(row[0]) if row else {}
    with _lock:
        exp, slots = _mem.get(k, (0, {}))
        return dict(slots) if exp > now else {}


def put(principal_id: str, role: str, conversation_id: str | None, slots: dict, session: str = "") -> None:
    if not conversation_id:
        return
    keep = {k: v for k, v in slots.items() if k in ("claim_no", "policy_no", "garage_id", "intent") and v}
    k = _key(principal_id, role, conversation_id, session)
    exp = time.time() + TTL_S
    con = _db()
    if con:
        with con:
            con.execute("INSERT INTO dialogue (k, exp, slots) VALUES (?, ?, ?) ON CONFLICT(k) DO UPDATE SET "
                        "exp = excluded.exp, slots = excluded.slots", (k, exp, json.dumps(keep)))
        con.close()
        return
    with _lock:
        _mem[k] = (exp, keep)


def state_ready() -> bool:
    con = _db()
    if con:
        con.close()
        return True
    return False

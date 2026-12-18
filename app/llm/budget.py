"""Model budgets kept in the /state SQLite: a daily call/token/spend counter and a per-session rate limit.

Fail closed: if the state store is unavailable or any cap is reached, the caller answers in local mode.
"""
from __future__ import annotations

import hashlib
import time
from datetime import datetime, timedelta, timezone

from .. import state_store
from . import settings

IST = timezone(timedelta(hours=5, minutes=30))


def _day() -> str:
    return datetime.now(IST).date().isoformat()


def _skey(session_key: str) -> str:
    return hashlib.sha256(session_key.encode()).hexdigest()[:24]


def check(session_key: str) -> str | None:
    """None when a model call may proceed for this request, otherwise the reason it may not."""
    cfg = settings.get()
    con = state_store.connect()
    if con is None:
        return "state_unavailable"
    try:
        row = con.execute("SELECT calls, tokens, usd FROM llm_daily WHERE day = ?", (_day(),)).fetchone() or (0, 0, 0.0)
        if row[0] >= cfg.daily_calls:
            return "daily_calls"
        if row[1] >= cfg.daily_tokens:
            return "daily_tokens"
        if row[2] > cfg.daily_usd or (cfg.daily_usd > 0 and row[2] >= cfg.daily_usd):
            return "daily_spend"
        now = time.time()
        k = _skey(session_key)
        con.execute("DELETE FROM llm_rate WHERE ts < ?", (now - 60,))
        n = con.execute("SELECT COUNT(*) FROM llm_rate WHERE k = ?", (k,)).fetchone()[0]
        if n >= cfg.session_per_min:
            return "session_rate"
        con.execute("INSERT INTO llm_rate (k, ts) VALUES (?, ?)", (k, now))
        return None
    except Exception:  # noqa: BLE001
        return "state_error"
    finally:
        con.close()


def can_call() -> str | None:
    """Daily caps only (checked before every single model call within a request)."""
    cfg = settings.get()
    con = state_store.connect()
    if con is None:
        return "state_unavailable"
    try:
        row = con.execute("SELECT calls, tokens, usd FROM llm_daily WHERE day = ?", (_day(),)).fetchone() or (0, 0, 0.0)
        if row[0] >= cfg.daily_calls:
            return "daily_calls"
        if row[1] >= cfg.daily_tokens:
            return "daily_tokens"
        if row[2] > cfg.daily_usd or (cfg.daily_usd > 0 and row[2] >= cfg.daily_usd):
            return "daily_spend"
        return None
    except Exception:  # noqa: BLE001
        return "state_error"
    finally:
        con.close()


def record(tokens: int, usd: float, fallback: bool = False) -> None:
    con = state_store.connect()
    if con is None:
        return
    try:
        con.execute("INSERT INTO llm_daily (day, calls, tokens, usd, fallbacks) VALUES (?, ?, ?, ?, ?) "
                    "ON CONFLICT(day) DO UPDATE SET calls = calls + excluded.calls, tokens = tokens + excluded.tokens, "
                    "usd = usd + excluded.usd, fallbacks = fallbacks + excluded.fallbacks",
                    (_day(), 0 if fallback else 1, int(tokens), float(usd), 1 if fallback else 0))
    finally:
        con.close()


def today() -> dict:
    con = state_store.connect()
    if con is None:
        return {}
    try:
        row = con.execute("SELECT calls, tokens, usd, fallbacks FROM llm_daily WHERE day = ?", (_day(),)).fetchone()
        return dict(zip(("calls", "tokens", "usd", "fallbacks"), row)) if row else {"calls": 0, "tokens": 0, "usd": 0.0, "fallbacks": 0}
    finally:
        con.close()

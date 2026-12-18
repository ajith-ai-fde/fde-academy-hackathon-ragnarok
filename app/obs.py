"""Structured logging and tracing. One JSON line per event, keyed by request ID. Never raw prompts, questions,
answers, PII or credentials: only IDs, categories, counts, model names and timings."""
from __future__ import annotations

import contextvars
import json
import logging
import time
import uuid

_rid: contextvars.ContextVar[str] = contextvars.ContextVar("rid", default="-")
_trace: contextvars.ContextVar[list | None] = contextvars.ContextVar("trace", default=None)
log = logging.getLogger("lanesure.events")

SAFE_KEYS = {"route", "mode", "role", "refused", "value_set", "sources", "ms", "model", "fallback", "reason", "tool",
             "ok", "tokens_in", "tokens_out", "calls", "attempt", "status", "path", "rounds", "check", "cost_usd", "kind"}


def new_request() -> str:
    rid = uuid.uuid4().hex[:12]
    _rid.set(rid)
    _trace.set([])
    return rid


def rid() -> str:
    return _rid.get()


def event(name: str, **fields) -> None:
    clean = {k: v for k, v in fields.items() if k in SAFE_KEYS and (v is None or isinstance(v, (bool, int, float, str)))}
    clean = {k: (v[:80] if isinstance(v, str) else v) for k, v in clean.items()}
    rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "rid": _rid.get(), "event": name, **clean}
    tr = _trace.get()
    if tr is not None and len(tr) < 50:
        tr.append(rec)
    log.info(json.dumps(rec, ensure_ascii=False))


def trace() -> list[dict]:
    return list(_trace.get() or [])

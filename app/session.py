"""Browser sessions and the signed-in UI route (SRD session contract, password fallback).

- Identity never comes from browser JSON. POST /session exchanges either a guest request (an isolated synthetic
  guest with no record access) or a pre-provisioned demo login for a short session. Login hashes come from the
  AUTH_CONFIG secret (JSON: {"CU-11503": "scrypt$<salt hex>$<hash hex>", ...}), never from the repository.
- The cookie carries an opaque random ID; only its SHA-256 is stored. HttpOnly, SameSite=Lax, Secure except on
  loopback HTTP. 15 minutes idle, 1 hour absolute. DELETE /session revokes it.
- POST /ui/ask needs the session cookie, the X-CSRF-Token from the session, and a same-origin request. It calls the
  same answer function as /ask with the server-derived principal.
- Without a writable state store, sign-in fails closed (503).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import secrets
import threading
import time
from typing import Literal

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

import queue

from . import access, config, obs, repository as repo, state_store
from .llm.orchestrator import respond
from .contracts import UiAsk

log = logging.getLogger("lanesure")
router = APIRouter()

COOKIE = "ls_session"
IDLE_S = 15 * 60
ABSOLUTE_S = 60 * 60
GUEST_ID = "GUEST"
DEDUP_S = 30
_attempts: dict[str, list[float]] = {}
_attempt_lock = threading.Lock()


class SignIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["guest", "password"]
    principal_id: str | None = Field(default=None, max_length=16)
    password: str | None = Field(default=None, max_length=128)


# ---- credentials --------------------------------------------------------------------------------------------------

def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    h = hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${h.hex()}"


def _logins() -> dict[str, str]:
    try:
        raw = json.loads(os.environ.get("AUTH_CONFIG") or "{}")
        return {repo.norm_id(k): v for k, v in raw.items() if isinstance(v, str) and v.startswith("scrypt$")}
    except (ValueError, AttributeError):
        return {}


def _check(principal_id: str, password: str) -> bool:
    stored = _logins().get(principal_id)
    # Always run the KDF so a missing account costs the same time as a wrong password.
    salt_hex, want = (stored.split("$")[1:3] if stored else ("00" * 16, "00" * 32))
    got = hash_password(password, bytes.fromhex(salt_hex)).split("$")[2]
    return bool(stored) and hmac.compare_digest(got, want)


def _limited(key: str, limit: int = 5, window: float = 60.0) -> bool:
    now = time.time()
    with _attempt_lock:
        recent = [t for t in _attempts.get(key, []) if now - t < window]
        recent.append(now)
        _attempts[key] = recent
        return len(recent) > limit


def _role_of(principal_id: str) -> str | None:
    if repo.CUSTOMER_RE.match(principal_id):
        return "customer" if repo.customer(principal_id) else None
    if repo.STAFF_RE.match(principal_id):
        row = repo.staff(principal_id)
        return row["role"] if row and row["role"] in ("claims_executive", "claims_manager") else None
    return None


# ---- session records ----------------------------------------------------------------------------------------------

def _h(v: str) -> str:
    return hashlib.sha256(v.encode()).hexdigest()


def _loopback(request: Request) -> bool:
    return (request.url.hostname or "") in ("127.0.0.1", "localhost", "::1", "testserver")


def _same_origin(request: Request) -> bool:
    origin = request.headers.get("origin") or request.headers.get("referer")
    if not origin:
        return request.headers.get("sec-fetch-site", "same-origin") in ("same-origin", "none")
    from urllib.parse import urlsplit
    return urlsplit(origin).netloc == (request.headers.get("x-forwarded-host") or request.headers.get("host") or "")


def _load(request: Request) -> dict | None:
    sid = request.cookies.get(COOKIE)
    if not sid or len(sid) > 128:
        return None
    con = state_store.connect()
    if not con:
        return None
    now = time.time()
    try:
        con.execute("DELETE FROM sessions WHERE seen < ? OR created < ?", (now - IDLE_S, now - ABSOLUTE_S))
        row = con.execute("SELECT principal, role, guest, csrf_hash, created FROM sessions WHERE k = ?", (_h(sid),)).fetchone()
        if not row:
            return None
        con.execute("UPDATE sessions SET seen = ? WHERE k = ?", (now, _h(sid)))
    finally:
        con.close()
    return {"key": _h(sid), "principal": row[0], "role": row[1], "guest": bool(row[2]), "csrf_hash": row[3],
            "expires": min(row[4] + ABSOLUTE_S, now + IDLE_S)}


def _profile(s: dict, csrf: str | None = None) -> dict:
    p = access.resolve_principal(s["principal"], s["role"]) if not s["guest"] else None
    out = {"signed_in": True, "guest": s["guest"], "role": s["role"],
           "password_sign_in": bool(_logins()),
           "name": "Guest (policy questions only)" if s["guest"] else (p.name if p else None),
           "principal_id": None if s["guest"] else s["principal"],
           "business_date": config.business_date().isoformat(), "expires_in": int(s["expires"] - time.time())}
    if csrf:
        out["csrf"] = csrf
    return out


@router.post("/session")
def create_session(body: SignIn, request: Request, response: Response):
    if not _same_origin(request):
        return JSONResponse(status_code=403, content={"detail": "cross-origin sign-in refused"})
    ip = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip()
    if body.mode == "guest":
        principal, role, guest = GUEST_ID, "customer", True
    else:
        pid = repo.norm_id(body.principal_id or "")
        if _limited(f"{ip}|{pid}") or _limited(ip, limit=20):
            return JSONResponse(status_code=429, content={"detail": "too many attempts, wait a minute"})
        role = _role_of(pid)
        if not body.password or not role or not _check(pid, body.password):
            log.info("sign-in refused")
            return JSONResponse(status_code=401, content={"detail": "ID or password not recognised"})
        principal, guest = pid, False
    con = state_store.connect()
    if not con:
        return JSONResponse(status_code=503, content={"detail": "sign-in is temporarily unavailable"})
    old = request.cookies.get(COOKIE)
    sid, csrf, now = secrets.token_urlsafe(32), secrets.token_urlsafe(24), time.time()
    try:
        if old:
            con.execute("DELETE FROM sessions WHERE k = ?", (_h(old),))      # rotate on every sign-in
        con.execute("INSERT INTO sessions (k, principal, role, guest, csrf_hash, created, seen) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (_h(sid), principal, role, int(guest), _h(csrf), now, now))
    finally:
        con.close()
    response.set_cookie(COOKIE, sid, max_age=ABSOLUTE_S, httponly=True, samesite="lax", secure=not _loopback(request), path="/")
    response.headers["Cache-Control"] = "no-store"
    return _profile({"principal": principal, "role": role, "guest": guest, "expires": now + IDLE_S}, csrf)


@router.get("/session")
def get_session(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    s = _load(request)
    if not s:
        return {"signed_in": False, "business_date": config.business_date().isoformat(),
                "password_sign_in": bool(_logins())}
    # A fresh CSRF token for a reloaded page: rotate it and store only its hash.
    csrf = secrets.token_urlsafe(24)
    con = state_store.connect()
    if con:
        try:
            con.execute("UPDATE sessions SET csrf_hash = ? WHERE k = ?", (_h(csrf), s["key"]))
        finally:
            con.close()
    return _profile(s, csrf)


@router.delete("/session")
def delete_session(request: Request, response: Response):
    s = _load(request)
    if s:
        con = state_store.connect()
        if con:
            try:
                con.execute("DELETE FROM sessions WHERE k = ?", (s["key"],))
                con.execute("DELETE FROM dedup WHERE k LIKE ?", (s["key"][:16] + "%",))
            finally:
                con.close()
    response.delete_cookie(COOKIE, path="/")
    response.headers["Cache-Control"] = "no-store"
    return {"signed_in": False}


@router.post("/ui/ask")
def ui_ask(body: UiAsk, request: Request):
    s = _load(request)
    if not s:
        return JSONResponse(status_code=401, content={"detail": "please sign in again"}, headers={"Cache-Control": "no-store"})
    token = request.headers.get("x-csrf-token", "")
    if not _same_origin(request) or not token or not hmac.compare_digest(_h(token), s["csrf_hash"]):
        return JSONResponse(status_code=403, content={"detail": "request refused"})
    q = body.question.strip()
    dkey = s["key"][:16] + hmac.new(s["key"].encode(), f"{body.conversation_id}|{q.lower()}".encode(), "sha256").hexdigest()
    con = state_store.connect()
    if con:
        try:
            con.execute("DELETE FROM dedup WHERE exp < ?", (time.time(),))
            hit = con.execute("SELECT body FROM dedup WHERE k = ?", (dkey,)).fetchone()
        finally:
            con.close()
        if hit:
            return JSONResponse(json.loads(hit[0]), headers={"Cache-Control": "no-store"})
    stream = "text/event-stream" in (request.headers.get("accept") or "")
    rid = obs.new_request()

    def compute(progress=None) -> dict:
        r = respond(q, s["principal"], s["role"], body.conversation_id, session=s["key"], progress=progress)
        out = r.public()
        display = {k: v for k, v in (r.display or {}).items() if k in ("choices", "breakdown", "trend")}
        if not r.refused:
            display["evidence"] = evidence_for(r.sources, s)
        if display:
            out["display"] = display
        out["mode"] = (r.meta or {}).get("mode", "local")
        m = r.meta or {}
        obs.event("ask", path="/ui/ask", role=s["role"], refused=r.refused, value_set=r.value is not None,
                  sources=len(r.sources), mode=m.get("mode"), route=m.get("route"), fallback=m.get("fallback") or m.get("reason"),
                  model=m.get("model"))
        c2 = state_store.connect()
        if c2:
            try:
                c2.execute("INSERT OR REPLACE INTO dedup (k, exp, body) VALUES (?, ?, ?)", (dkey, time.time() + DEDUP_S, json.dumps(out)))
            finally:
                c2.close()
        return out

    if not stream:
        try:
            out = compute()
        except Exception:  # noqa: BLE001
            log.exception("ui ask failed")
            return JSONResponse(status_code=503, content={"detail": "The service is temporarily unavailable. Please try again."})
        return JSONResponse(out, headers={"Cache-Control": "no-store", "X-Request-ID": rid})

    # Server-sent events: progress while tools run, then the checked answer in chunks, then the full payload.
    # The answer is released only after the output checks pass, so no unchecked model text ever reaches the page.
    events: queue.Queue = queue.Queue()

    def work():
        obs._rid.set(rid)
        try:
            events.put(("done", compute(lambda text: events.put(("status", {"text": text})))))
        except Exception:  # noqa: BLE001
            log.exception("ui ask failed")
            events.put(("error", {"detail": "The service is temporarily unavailable. Please try again."}))

    threading.Thread(target=work, daemon=True).start()

    def sse():
        yield "event: status\ndata: " + json.dumps({"text": "Reading your question"}) + "\n\n"
        while True:
            try:
                kind, data = events.get(timeout=60)
            except queue.Empty:
                yield "event: error\ndata: " + json.dumps({"detail": "timed out"}) + "\n\n"
                return
            if kind == "status":
                yield "event: status\ndata: " + json.dumps(data) + "\n\n"
                continue
            if kind == "done":
                words = data.get("answer", "").split(" ")
                for i in range(0, len(words), 6):
                    yield "event: token\ndata: " + json.dumps({"text": " ".join(words[i:i + 6]) + (" " if i + 6 < len(words) else "")}) + "\n\n"
            yield f"event: {kind}\ndata: " + json.dumps(data) + "\n\n"
            return

    return StreamingResponse(sse(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no", "X-Request-ID": rid})


# ---- evidence panel -----------------------------------------------------------------------------------------------

DOC_LABEL = {"wording": "Policy wording", "addon": "Add-on wording", "sop": "Claims desk SOP", "manual": "Motor claims manual",
             "circular": "Circular", "bulletin": "Weekly bulletin", "faq": "Customer FAQ", "rate_table": "Rate tables",
             "garage_list": "Network garage list", "labour": "Labour rate card", "grievance": "Grievance policy",
             "visual": "Reviewed image", "letter": "Authorisation letter", "rate_card": "Rate card"}


def evidence_for(sources: list[str], s: dict) -> list[dict]:
    """Safe excerpts for the source chips: only units this caller's role may see, always redacted, never restricted
    files, raw scans, transcripts or database rows."""
    from .retrieval import eligible, load
    ix = load()
    principal = None if s["guest"] else access.resolve_principal(s["principal"], s["role"])
    role = "customer" if s["guest"] else s["role"]
    out = []
    for src in sources[:8]:
        if src.startswith("database"):
            out.append({"source": src, "label": "Claims database (read-only)", "file": None, "locator": src.split(":", 1)[-1].strip(),
                        "excerpt": None, "note": "Figures read from LaneSure's claims records for this question."})
            continue
        file, _, loc = src.partition(", ")
        c = ix.chunk(file, loc) if loc else None
        item = {"source": src, "file": file, "locator": loc or None, "label": None, "excerpt": None, "note": None}
        if c and eligible(c, role, allow_status=True):
            item["label"] = DOC_LABEL.get(c.get("doc_type")) or (c.get("doc_title") or "Document")[:60]
            text = " ".join(c["text"].split())
            item["excerpt"] = access.redact_text(text[:420] + ("…" if len(text) > 420 else ""), principal)
            bits = []
            if c.get("version"):
                bits.append(f"version {c['version']}")
            if c.get("effective_from"):
                bits.append(f"effective {c['effective_from']}")
            if c.get("status") and c["status"] not in ("issued", "current"):
                bits.append(f"status: {c['status']}")
            item["note"] = ", ".join(bits) or None
        elif c is None and file:
            meta = next((f for f in ix.data["files"] if f["file"] == file), None)
            if meta and meta["outcome"] == "restricted":
                item["note"] = "Restricted file: shown only as a citation."
        out.append(item)
    return out

"""FastAPI service: the kit's POST /ask, the signed-in UI routes, health probes and the built web app."""
from __future__ import annotations

import logging
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import config, dialogue, repository
from .answer import answer
from .contracts import AskRequest, AskResponse
from .retrieval import load

log = logging.getLogger("lanesure")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

app = FastAPI(title="LaneSure Claims Desk", version="1.0",
              description="Claims-desk assistant for LaneSure General Insurance (fictional, synthetic data). "
                          "POST /ask follows the RAGnarök contract in hackathon/API.md.")
STATIC = config.APP_DIR / "static"


@app.on_event("startup")
def _warm() -> None:
    t0 = time.time()
    ix = load()
    log.info("index ready: %d units, fingerprint %s, %.1fs", len(ix.chunks), ix.fingerprint, time.time() - t0)


@app.exception_handler(RequestValidationError)
async def _invalid(request: Request, exc: RequestValidationError):
    known = {"", "question", "user", "user.id", "user.role", "conversation_id"}
    fields = sorted({f if f in known else "unexpected field"
                     for f in (".".join(str(x) for x in e.get("loc", [])[1:]) for e in exc.errors())})
    return JSONResponse(status_code=422, content={"detail": "invalid request", "fields": fields})


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest) -> dict:
    """The kit contract. The caller's user object is trusted only as far as the snapshot confirms it."""
    rid = uuid.uuid4().hex[:8]
    t0 = time.time()
    if not config.synthetic_demo():
        return JSONResponse(status_code=403, content={"detail": "synthetic /ask is disabled"})
    try:
        r = answer(req.question, req.user.id, req.user.role, req.conversation_id)
    except Exception:  # noqa: BLE001 - a service failure is retryable, never a made-up decision
        log.exception("ask %s failed", rid)
        return JSONResponse(status_code=503, content={"detail": "temporarily unavailable, please retry"})
    log.info("ask %s role=%s refused=%s value=%s sources=%d %.0fms", rid, req.user.role, r.refused,
             "set" if r.value is not None else "none", len(r.sources), (time.time() - t0) * 1000)
    return r.public()


@app.get("/healthz")
def healthz() -> dict:
    return {"status": "ok"}


@app.get("/readyz")
def readyz():
    try:
        ix = load()
        with repository.connect() as con:
            con.execute("SELECT 1 FROM claims LIMIT 1").fetchone()
        ok = bool(ix.chunks)
        return JSONResponse(status_code=200 if ok else 503,
                            content={"status": "ready" if ok else "not ready", "index": ix.fingerprint, "units": len(ix.chunks),
                                     "state_store": "sqlite" if dialogue.state_ready() else "memory",
                                     "business_date": config.business_date().isoformat(), "model_mode": config.model_mode()})
    except Exception as e:  # noqa: BLE001
        return JSONResponse(status_code=503, content={"status": "not ready", "reason": type(e).__name__})


try:
    from .ui import router as ui_router   # signed-in UI routes (Wave 2B/3A)
    app.include_router(ui_router)
except ImportError:  # pragma: no cover
    pass

if (STATIC / "assets").exists():
    app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")


@app.get("/", include_in_schema=False)
def index():
    page = STATIC / "index.html"
    if page.exists():
        return FileResponse(page, headers={"Cache-Control": "no-store"})
    return JSONResponse({"service": "LaneSure Claims Desk", "ask": "POST /ask", "docs": "/docs"})

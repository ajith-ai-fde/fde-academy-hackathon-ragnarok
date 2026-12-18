"""FastAPI service: the kit's POST /ask, the signed-in UI routes, health probes and the built web app."""
from __future__ import annotations

import logging
import time
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import config, dialogue, obs, repository
from .llm import budget as llm_budget, settings as llm_settings
from .llm.orchestrator import respond
from .contracts import AskRequest, AskResponse
from .retrieval import load

log = logging.getLogger("lanesure")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("openai").setLevel(logging.WARNING)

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
    rid = obs.new_request()
    t0 = time.time()
    if not config.synthetic_demo():
        return JSONResponse(status_code=403, content={"detail": "synthetic /ask is disabled"})
    try:
        r = respond(req.question, req.user.id, req.user.role, req.conversation_id)
    except Exception:  # noqa: BLE001 - a service failure is retryable, never a made-up decision
        log.exception("ask %s failed", rid)
        return JSONResponse(status_code=503, content={"detail": "temporarily unavailable, please retry"}, headers={"X-Request-ID": rid})
    m = r.meta or {}
    obs.event("ask", path="/ask", role=req.user.role, refused=r.refused, value_set=r.value is not None, sources=len(r.sources),
              mode=m.get("mode"), route=m.get("route"), fallback=m.get("fallback") or m.get("reason"), model=m.get("model"),
              ms=int((time.time() - t0) * 1000))
    return JSONResponse(r.public(), headers={"X-Request-ID": rid})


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
                                     "business_date": config.business_date().isoformat(), "model_mode": config.model_mode(),
                                     "llm": {"enabled": llm_settings.enabled(), "chain": list(llm_settings.get().chain) if llm_settings.enabled() else [],
                                             "today": llm_budget.today() if llm_settings.enabled() else {}}})
    except Exception as e:  # noqa: BLE001
        return JSONResponse(status_code=503, content={"status": "not ready", "reason": type(e).__name__})


from .session import router as session_router  # noqa: E402 - signed-in UI routes

app.include_router(session_router)

if (STATIC / "assets").exists():
    app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")


@app.get("/", include_in_schema=False)
def index():
    page = STATIC / "index.html"
    if page.exists():
        return FileResponse(page, headers={"Cache-Control": "no-store"})
    return JSONResponse({"service": "LaneSure Claims Desk", "ask": "POST /ask", "docs": "/docs"})

"""OpenAI-compatible chat client for OpenRouter with a model chain, bounded retries with backoff, a per-model
circuit breaker, prompt/token caps and budget accounting. Free models only unless LLM_ALLOW_PAID=1."""
from __future__ import annotations

import concurrent.futures as cf
import json
import os
import re
import random
import threading
import time
from dataclasses import dataclass, field

from .. import obs
from . import budget, settings


class EmptyReply(Exception):
    """The model returned neither text nor a tool call (for example it ran out of tokens while reasoning)."""


class LLMUnavailable(Exception):
    """No model produced a usable message within the budget. `reason` is a short category for logs."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass
class Completion:
    message: dict
    model: str
    tokens_in: int = 0
    tokens_out: int = 0
    usd: float = 0.0
    attempts: list[str] = field(default_factory=list)


_open_until: dict[str, float] = {}
_quota_until = 0.0          # account-wide daily free quota exhausted: no model is called until the provider's reset
DAILY_RE = re.compile(r"per-day|free_tier_daily", re.I)
RESET_RE = re.compile(r"X-RateLimit-Reset\W+(\d{10,13})")
_failures: dict[str, int] = {}
_lock = threading.Lock()
_client = None
_pool = cf.ThreadPoolExecutor(max_workers=8, thread_name_prefix="llm")
_transport = None   # tests inject a fake: callable(model, messages, tools, max_tokens, timeout) -> dict


def set_transport(fn) -> None:
    global _transport, _quota_until
    _transport = fn
    _quota_until = 0.0
    with _lock:
        _open_until.clear()
        _failures.clear()


def free_model(model: str) -> bool:
    return model.endswith(":free") or model == "openrouter/free"


def _sdk():
    global _client
    if _client is None:
        from openai import OpenAI
        cfg = settings.get()
        _client = OpenAI(base_url=cfg.base_url, api_key=settings.api_key(), max_retries=0,
                         default_headers={"X-Title": "LaneSure Claims Desk"})
    return _client


def _call(model: str, messages: list[dict], tools: list[dict] | None, max_tokens: int, timeout: float) -> dict:
    if _transport is not None:
        return _transport(model, messages, tools, max_tokens, timeout)
    kw = {"model": model, "messages": messages, "max_tokens": max_tokens, "temperature": 0, "timeout": timeout,
          "extra_body": {"usage": {"include": True}}}     # OpenRouter returns the real cost of each call
    if os.environ.get("LLM_REASONING", "off") == "off":
        # Reasoning models spent the whole token budget thinking and returned no text (4% of rewrites in run 4).
        # The rewrite and tool choice need no long reasoning: the engine has already decided.
        kw["extra_body"]["reasoning"] = {"enabled": False}
    if tools:
        kw["tools"] = tools
        kw["tool_choice"] = "auto"
    r = _sdk().chat.completions.create(**kw)
    if not r.choices:
        raise ValueError("empty choices")
    m = r.choices[0].message
    msg = {"role": "assistant", "content": m.content or ""}
    if m.tool_calls:
        msg["tool_calls"] = [{"id": tc.id, "type": "function", "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                             for tc in m.tool_calls]
    u = r.usage
    cost = (getattr(u, "cost", None) or (getattr(u, "model_extra", None) or {}).get("cost")) if u else None
    return {"message": msg, "model": getattr(r, "model", model) or model, "tokens_in": getattr(u, "prompt_tokens", 0) or 0,
            "tokens_out": getattr(u, "completion_tokens", 0) or 0, "usd": float(cost or 0.0)}


def _status_of(e: Exception) -> int | None:
    return getattr(e, "status_code", None) or getattr(getattr(e, "response", None), "status_code", None)


def _daily_quota(e: Exception) -> bool:
    """OpenRouter's account-wide free quota: every free model will refuse until the reset, so stop calling all of them."""
    global _quota_until
    text = str(e) + " " + json.dumps(getattr(e, "body", None) or {}, default=str)
    if not DAILY_RE.search(text):
        return False
    m = RESET_RE.search(text)
    reset = int(m.group(1)) / (1000 if m and len(m.group(1)) == 13 else 1) if m else 0
    _quota_until = reset if time.time() < reset < time.time() + 86400 else time.time() + 3600
    return True


def chat(messages: list[dict], tools: list[dict] | None = None, deadline: float | None = None) -> Completion:
    cfg = settings.get()
    if settings.api_key() is None and _transport is None:
        raise LLMUnavailable("no_key")
    size = sum(len(str(m.get("content") or "")) for m in messages)
    if size > cfg.max_prompt_chars:
        raise LLMUnavailable("prompt_too_large")
    if _quota_until > time.time():
        raise LLMUnavailable("provider_daily_quota")
    deadline = deadline or time.time() + cfg.deadline_s
    allow_paid = os.environ.get("LLM_ALLOW_PAID") == "1"
    attempts: list[str] = []
    for model in cfg.chain:
        if not free_model(model) and not (allow_paid and cfg.daily_usd > 0):
            attempts.append(f"{model}:not_free")   # paid models need LLM_ALLOW_PAID=1 and a positive LLM_DAILY_USD
            continue
        with _lock:
            if _open_until.get(model, 0) > time.time():
                attempts.append(f"{model}:circuit_open")
                continue
        for attempt in range(2):
            left = deadline - time.time()
            if left < 1.5:
                raise LLMUnavailable("deadline")
            why = budget.can_call()
            if why:
                raise LLMUnavailable(why)
            t0 = time.time()
            try:
                limit = min(cfg.call_timeout_s, left - 1.0)
                fut = _pool.submit(_call, model, messages, tools, cfg.max_tokens, limit)
                try:
                    out = fut.result(timeout=limit)   # hard wall-clock cap; a late reply is discarded
                except cf.TimeoutError:
                    fut.cancel()
                    raise TimeoutError("call deadline")
                budget.record(out["tokens_in"] + out["tokens_out"], out["usd"])
                msg = out["message"]
                if not (msg.get("content") or "").strip() and not msg.get("tool_calls"):
                    raise EmptyReply("empty")
                obs.event("llm_call", model=model, ok=True, attempt=attempt, ms=int((time.time() - t0) * 1000),
                          tokens_in=out["tokens_in"], tokens_out=out["tokens_out"], cost_usd=out["usd"])
                with _lock:
                    _failures[model] = 0
                return Completion(out["message"], out["model"], out["tokens_in"], out["tokens_out"], out["usd"], attempts)
            except LLMUnavailable:
                raise
            except Exception as e:  # noqa: BLE001 - provider errors are categorised, never surfaced
                status = _status_of(e)
                kind = f"http_{status}" if status else type(e).__name__
                if status == 429 and _daily_quota(e):
                    obs.event("llm_call", model=model, ok=False, attempt=attempt, status="daily_quota")
                    raise LLMUnavailable("provider_daily_quota")
                attempts.append(f"{model}:{kind}")
                obs.event("llm_call", model=model, ok=False, attempt=attempt, status=kind, ms=int((time.time() - t0) * 1000))
                with _lock:
                    _failures[model] = _failures.get(model, 0) + 1
                    if _failures[model] >= 3 or status in (401, 402, 403):
                        _open_until[model] = time.time() + 60
                if status in (400, 401, 402, 403, 404, 429) or isinstance(e, (TimeoutError, EmptyReply)):
                    break   # slow, rate-limited or refused: try the next model rather than wait on this one
                if attempt == 0:
                    time.sleep(min(0.4 + random.random() * 0.4, max(0.0, deadline - time.time() - 1.5)))
    raise LLMUnavailable("chain_exhausted")

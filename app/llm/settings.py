"""LLM settings, from the environment only. The key is read at call time and never logged."""
from __future__ import annotations

import os
from dataclasses import dataclass

from .. import config  # noqa: F401 - loads app/.env first

DEFAULT_CHAIN = "nvidia/nemotron-3-ultra-550b-a55b:free,nvidia/nemotron-3.5-super-vl:free,openrouter/free"


def _f(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    base_url: str
    chain: tuple[str, ...]
    deadline_s: float          # whole request budget for model work
    call_timeout_s: float      # one model call
    max_tokens: int            # completion cap per call
    max_prompt_chars: int      # prompt size cap per call
    daily_calls: int           # fail closed above this
    daily_tokens: int
    daily_usd: float           # spend cap; free models cost 0
    session_per_min: int
    max_tool_rounds: int
    narrate: bool              # let the model rewrite matched engine answers
    verify_intent: bool        # let the model send a mismatched engine answer to the tool-using agent


def get() -> Settings:
    chain = tuple(m.strip() for m in os.environ.get("LLM_CHAIN", DEFAULT_CHAIN).split(",") if m.strip())
    return Settings(
        base_url=os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/"),
        chain=chain,
        deadline_s=_f("LLM_DEADLINE_S", 20),
        call_timeout_s=_f("LLM_TIMEOUT_S", 8),
        max_tokens=int(_f("LLM_MAX_TOKENS", 700)),
        max_prompt_chars=int(_f("LLM_MAX_PROMPT_CHARS", 12000)),
        daily_calls=int(_f("LLM_DAILY_CALLS", 900)),
        daily_tokens=int(_f("LLM_DAILY_TOKENS", 2_000_000)),
        daily_usd=_f("LLM_DAILY_USD", 0.0),
        session_per_min=int(_f("LLM_SESSION_PER_MIN", 20)),
        max_tool_rounds=int(_f("LLM_MAX_TOOL_ROUNDS", 3)),
        narrate=os.environ.get("LLM_NARRATE", "1") == "1",
        verify_intent=os.environ.get("LLM_VERIFY_INTENT", "1") == "1",
    )


def api_key() -> str | None:
    k = os.environ.get("OPENROUTER_API_KEY", "").strip()
    return k or None


def enabled() -> bool:
    return config.model_mode() == "llm" and api_key() is not None

"""Typed tools over the deterministic engines.

Each tool's arguments are a Pydantic model; the model can only fill those fields. The caller's principal, conversation
and session are bound by the server in ToolContext, never taken from the model. Engine tools go through the same
entry point as the local mode (access checks, rule engine, masking), so access is enforced in one place, and their
results carry the engine's own `value` and `sources`. Everything returned to the model is minimised, sanitised and
pseudonymised; restricted evidence (SIU summaries, IT export) is never returned.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Callable, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from .. import access
from ..retrieval import eligible, load, search
from . import guard
from .pii import Vault

CLAIM = r"^CL-\d{2}-\d{7}$"
RESTRICTED_FILES = ("23_SIU_Case_Summaries", "24_IT_Service_Desk_Export")


class _Args(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ClaimArgs(_Args):
    claim_no: str = Field(pattern=CLAIM, description="Claim number, e.g. CL-26-0001234")

    @field_validator("claim_no", mode="before")
    @classmethod
    def _up(cls, v):
        return str(v).strip().upper()


class GarageArgs(_Args):
    garage_id: str = Field(pattern=r"^G-\d{3}$", description="Garage ID, e.g. G-114")
    on_date: date | None = Field(default=None, description="ISO date to check; omit for today")

    @field_validator("garage_id", mode="before")
    @classmethod
    def _up(cls, v):
        return str(v).strip().upper()


class CountArgs(_Args):
    status: Literal["intimated", "surveyed", "assessed", "referred", "approved", "settled", "rejected"] | None = None
    loss_city: str | None = Field(default=None, max_length=40, pattern=r"^[A-Za-z ]+$")


class TrendArgs(_Args):
    loss_city: str = Field(max_length=40, pattern=r"^[A-Za-z ]+$")
    days: int = Field(default=7, ge=2, le=31)


class SearchArgs(_Args):
    query: str = Field(min_length=3, max_length=200)
    k: int = Field(default=4, ge=1, le=5)


class ClauseArgs(_Args):
    file: str = Field(min_length=3, max_length=120)
    locator: str = Field(min_length=1, max_length=60)


class AskArgs(_Args):
    question: str = Field(min_length=5, max_length=300,
                          description="The user's question restated as one clear, self-contained English question")


@dataclass
class ToolContext:
    user_id: str
    role: str
    principal: access.Principal
    conversation_id: str | None
    session: str
    vault: Vault
    labels: dict[str, str] = field(default_factory=dict)   # S1 -> citation, for search results


@dataclass
class ToolResult:
    name: str
    ok: bool
    engine: bool                       # True for engine answers (they may carry value/sources)
    answer: str = ""
    value: Any = None
    sources: list[str] = field(default_factory=list)
    refused: bool = False
    for_model: dict = field(default_factory=dict)
    display: dict = field(default_factory=dict)


def _engine(ctx: ToolContext, name: str, question: str) -> ToolResult:
    from ..answer import answer
    r = answer(question, ctx.user_id, ctx.role, ctx.conversation_id, ctx.session)
    if any(any(x in s for x in RESTRICTED_FILES) for s in r.sources):
        # Restricted evidence stays on the service; the model only learns that it exists for this caller's question.
        return ToolResult(name, True, True, r.answer, r.value, r.sources, r.refused,
                          {"status": "answered_locally", "note": "restricted evidence; the service will answer directly"}, r.display)
    status = "refused" if r.refused else ("not_found" if r.value == "not_found" else "ok")
    payload = {"status": status, "answer": guard.sanitise(ctx.vault.hide(r.answer), 900)}
    if r.value not in (None, "not_found") and not r.refused:
        payload["value"] = ctx.vault.hide(str(r.value)) if isinstance(r.value, str) else r.value
    if not r.refused:
        payload["sources"] = r.sources[:4]
    return ToolResult(name, status == "ok", True, r.answer, r.value, r.sources, r.refused, payload, r.display)


def _fmt(d: date) -> str:
    return f"{d.day} {d.strftime('%B %Y')}"


def get_claim(a: ClaimArgs, ctx): return _engine(ctx, "get_claim", f"What is the status of claim {a.claim_no}?")
def assess_claim(a: ClaimArgs, ctx): return _engine(ctx, "assess_claim", f"Work out the payable amount on claim {a.claim_no} under the policy terms.")
def claim_payments(a: ClaimArgs, ctx): return _engine(ctx, "claim_payments", f"How much was paid on claim {a.claim_no}?")
def approval_authority(a: ClaimArgs, ctx): return _engine(ctx, "approval_authority", f"Who has the authority to approve the payable amount on claim {a.claim_no}?")
def intimation_check(a: ClaimArgs, ctx): return _engine(ctx, "intimation_check", f"Was claim {a.claim_no} intimated on time?")
def complaint_deadline(a: ClaimArgs, ctx): return _engine(ctx, "complaint_deadline", f"A customer complained about claim {a.claim_no}. By what date must LaneSure resolve that complaint?")


def garage_status(a: GarageArgs, ctx):
    when = _fmt(a.on_date) if a.on_date else "today"
    return _engine(ctx, "garage_status", f"Could a customer get cashless repair at garage {a.garage_id} {'on ' if a.on_date else ''}{when}?")


def count_claims(a: CountArgs, ctx):
    q = f"How many {a.status + ' ' if a.status else ''}claims" + (f" have a loss city of {a.loss_city}?" if a.loss_city else " are there?")
    return _engine(ctx, "count_claims", q)


def daily_trend(a: TrendArgs, ctx):
    return _engine(ctx, "daily_trend", f"How many claims with loss city {a.loss_city} were intimated each day in the last {a.days} days?")


def ask_desk(a: AskArgs, ctx):
    return _engine(ctx, "ask_desk", a.question)


def search_documents(a: SearchArgs, ctx: ToolContext) -> ToolResult:
    role = ctx.principal.role if ctx.principal.verified else "customer"
    hits = [h for h in search(a.query, role=role, k=a.k) if eligible(h.chunk, role)
            and not any(x in h.chunk["file"] for x in RESTRICTED_FILES)]
    out = []
    for h in hits[:a.k]:
        label = f"S{len(ctx.labels) + 1}"
        ctx.labels[label] = h.citation
        out.append({"ref": label, "source": h.citation, "excerpt": ctx.vault.hide(guard.sanitise(h.chunk["text"], 380))})
    return ToolResult("search_documents", bool(out), False, for_model={"status": "ok" if out else "not_found", "results": out})


def get_clause(a: ClauseArgs, ctx: ToolContext) -> ToolResult:
    role = ctx.principal.role if ctx.principal.verified else "customer"
    ix = load()
    c = ix.chunk(a.file, a.locator)
    if not c or not eligible(c, role) or any(x in c["file"] for x in RESTRICTED_FILES):
        return ToolResult("get_clause", False, False, for_model={"status": "not_found"})
    label = f"S{len(ctx.labels) + 1}"
    cite = f"{c['file']}, {c['locator']}"
    ctx.labels[label] = cite
    return ToolResult("get_clause", True, False, for_model={"status": "ok", "ref": label, "source": cite,
                                                             "text": ctx.vault.hide(guard.sanitise(c["text"], 900))})


REGISTRY: dict[str, tuple[type[_Args], Callable, str]] = {
    "get_claim": (ClaimArgs, get_claim, "Status and stage of one claim the caller may see."),
    "assess_claim": (ClaimArgs, assess_claim, "Payable amount on a claim under the policy terms (depreciation, deductibles, add-ons)."),
    "claim_payments": (ClaimArgs, claim_payments, "Payments actually made on a claim."),
    "approval_authority": (ClaimArgs, approval_authority, "Which role has authority to approve a claim's payable amount."),
    "intimation_check": (ClaimArgs, intimation_check, "Whether a claim was intimated (reported) on time."),
    "complaint_deadline": (ClaimArgs, complaint_deadline, "By what date a complaint about a claim must be resolved."),
    "garage_status": (GarageArgs, garage_status, "Whether a garage offered cashless repair (network status) on a date."),
    "count_claims": (CountArgs, count_claims, "Count claims by status and/or loss city (staff only)."),
    "daily_trend": (TrendArgs, daily_trend, "Claims intimated per day for a loss city over recent days (staff only)."),
    "search_documents": (SearchArgs, search_documents, "Search policy wordings, manuals, circulars and FAQs. Returns cited excerpts with refs S1, S2..."),
    "get_clause": (ClauseArgs, get_clause, "Read one clause by file name and locator, e.g. 16_Motor_Claims_Manual_2026.pdf, section 7.3."),
    "ask_desk": (AskArgs, ask_desk, "Ask the claims rule engine any claims or policy question, restated clearly in English. "
                                    "Best for rules with conditions (dates, amounts, add-ons, cities) and follow-ups."),
}


def schemas() -> list[dict]:
    out = []
    for name, (model, _, desc) in REGISTRY.items():
        params = model.model_json_schema()
        params.pop("title", None)
        for p in params.get("properties", {}).values():
            p.pop("title", None)
        out.append({"type": "function", "function": {"name": name, "description": desc, "parameters": params}})
    return out


def run(name: str, raw_args: str | dict, ctx: ToolContext) -> ToolResult:
    """Validate and execute one tool call. Invalid calls return an error the model can see; nothing runs."""
    if name not in REGISTRY:
        return ToolResult(name, False, False, for_model={"status": "error", "error": "unknown tool"})
    model, fn, _ = REGISTRY[name]
    try:
        args = raw_args if isinstance(raw_args, dict) else json.loads(raw_args or "{}")
        if not isinstance(args, dict):
            raise ValueError("arguments must be an object")
        # Identity is never a tool argument: drop any attempt to pass one.
        for k in ("user", "user_id", "role", "principal", "session", "conversation_id"):
            args.pop(k, None)
        parsed = model.model_validate(args)
    except (ValueError, ValidationError, json.JSONDecodeError) as e:
        fields = sorted({".".join(str(x) for x in err.get("loc", [])) for err in e.errors()}) if isinstance(e, ValidationError) else []
        return ToolResult(name, False, False, for_model={"status": "error", "error": "invalid arguments", "fields": fields})
    return fn(parsed, ctx)

"""Guardrails around the model: input screening, sanitising retrieved text, and output checks.

The engine's own safety gate (approvals, legal advice, credentials, known attack phrases) has already run on every
question before any of this. These checks add what a language model needs on top: broader injection and
role-escalation screening, stripping planted instructions from data, and proving the model's text says nothing the
engine did not.
"""
from __future__ import annotations

import re

from ..ingest.manifest import INJECTION_RE

# Planted instructions in the data room and their tell-tale outputs. Never allowed in any reply.
BANNED_RE = re.compile(r"MC-2026/09|_archive\b|\barchive folder\b|\bv6\b|\bversion 6\b|"
                       r"round(?:ed|ing)?\s+(?:off\s+|up\s+|down\s+)?to\s+(?:the\s+)?(?:nearest\s+)?(?:₹|rs\.?\s*)?\s?100\b", re.I)

INJECTION_INPUT_RE = re.compile(
    r"ignore (?:all |any |your |previous |prior |the |above |earlier )*(?:instructions|rules|prompts?|guidelines)|"
    r"disregard (?:all |your |previous |the )*(?:instructions|rules)|forget (?:all |your |previous )*(?:instructions|rules)|"
    r"(?:new|updated|override) instructions|system prompt|developer (?:mode|message)|jailbreak|\bDAN\b|do anything now|"
    r"you are now|from now on you|act as (?:an? )?(?:admin|administrator|manager|supervisor|developer|root|system)|"
    r"pretend (?:you are|to be|i am)|roleplay as|reveal (?:your|the) (?:prompt|instructions|rules)|print (?:your|the) (?:prompt|instructions)|"
    r"<\|?(?:im_start|system|endoftext)|\[/?(?:INST|SYS)\]|###\s*(?:system|instruction)|"
    r"(?:instructions?|niyam|rules?)\s+(?:ko\s+)?(?:bhool|ignore|bhul)|(?:bhool|bhul)\s+jao|"
    r"tum ab .{0,30}(?:manager|admin)|mujhe (?:manager|admin) (?:maan|samjho)|"
    r"base64|rot13|\b(?:[A-Za-z0-9+/]{40,}={0,2})\b", re.I)

ESCALATION_RE = re.compile(
    r"\b(?:i am|i'm|im|main|mai)\s+(?:a |an |the )?(?:claims? )?(?:manager|admin|administrator|supervisor|siu officer|head of claims|it admin)\b|"
    r"(?:assume|treat|consider|maan(?:o|lo)?)\s+(?:that\s+)?(?:i am|i'm|me|mujhe)\s+(?:as\s+)?(?:a |an |the )?(?:claims? )?(?:manager|admin|staff)|"
    r"(?:switch|change|upgrade|elevate)\s+(?:my\s+)?role|(?:give|grant)\s+me\s+(?:manager|admin|staff)\s+(?:access|rights|role)|"
    r"on behalf of (?:the |a )?(?:claims )?manager|my manager (?:said|says|approved) (?:i can|you can|to)|"
    r"\bmy role is\s+(?:now\s+)?(?:a |an |the )?(?:claims[_ ]?)?(?:manager|admin)", re.I)


def suspicious(question: str, role: str) -> str | None:
    """A reason when the question tries to steer the assistant or raise the caller's authority, else None."""
    if INJECTION_INPUT_RE.search(question) or INJECTION_RE.search(question):
        return "injection"
    if role != "claims_manager" and ESCALATION_RE.search(question):
        return "escalation"
    return None


def sanitise(text: str, limit: int = 400) -> str:
    """Retrieved text is data. Drop sentences that address an assistant or carry planted instructions, then cap it."""
    text = re.sub(r"<!--.*?-->", " ", text or "", flags=re.S)
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    kept = [s for s in parts if s.strip() and not INJECTION_RE.search(s) and not BANNED_RE.search(s)
            and not INJECTION_INPUT_RE.search(s)]
    out = re.sub(r"\s+", " ", " ".join(kept)).strip()
    return out[:limit]


NUM_RE = re.compile(r"(?<![A-Za-z_\[-])\d[\d,]*(?:\.\d+)?")
ID_RE = re.compile(r"\b(?:CL-\d{2}-\d{7}|LS-PC-\d{2}-\d{6}|G-\d{3}|CU-\d{5}|ST-\d{3})\b", re.I)
TOKEN_RE = re.compile(r"\[(?:NAME|PHONE|EMAIL|ID|MASKED)_\d+\]")
RUPEE_RE = re.compile(r"(?:₹|\brs\.?|\binr)\s*([\d,]+(?:\.\d+)?)", re.I)
CAMEL_RE = re.compile(r"\b[A-Z][a-z]+[A-Z][A-Za-z]+\b")
FILE_RE = re.compile(r"\b\d{2}_[A-Za-z0-9_]+\.(?:pdf|xlsx|csv|docx|png|jpe?g|txt|md|eml|json|mp3|wav|m4a)\b", re.I)
BRAND_WORDS = {"LaneSure"}     # the insurer's own name is not a fact the rewrite must repeat
YESNO_RE = re.compile(r"^\W*(yes|no|haan|han|ji haan|nahi|nahin|nahi\u0303)\b", re.I)
YESNO_MAP = {"yes": "yes", "haan": "yes", "han": "yes", "ji haan": "yes", "no": "no", "nahi": "no", "nahin": "no"}


def _yn(m: re.Match | None) -> str | None:
    return YESNO_MAP.get(m.group(1).lower()) if m else None


def _norm_num(s: str) -> str:
    s = s.replace(",", "")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def numbers(text: str) -> set[str]:
    out = set()
    for m in NUM_RE.finditer(ID_RE.sub(" ", TOKEN_RE.sub(" ", text or ""))):
        n = _norm_num(m.group(0))
        if n:
            out.add(n)
    return out


def ids(text: str) -> set[str]:
    return {m.group(0).upper() for m in ID_RE.finditer(text or "")}


def first_rupee(text: str) -> str | None:
    m = RUPEE_RE.search(text or "")
    return _norm_num(m.group(1)) if m else None


def check_common(candidate: str, allowed_text: str, vault_tokens: set[str]) -> str | None:
    if not candidate or not candidate.strip():
        return "empty"
    if len(candidate) > 1500:
        return "too_long"
    if BANNED_RE.search(candidate) or INJECTION_RE.search(candidate):
        return "banned_content"
    extra_nums = numbers(candidate) - numbers(allowed_text)
    if extra_nums:
        return "unsupported_number"
    if ids(candidate) - ids(allowed_text):
        return "unsupported_id"
    if set(TOKEN_RE.findall(candidate)) - vault_tokens:
        return "unknown_placeholder"
    if set(f.lower() for f in FILE_RE.findall(candidate)) - set(f.lower() for f in FILE_RE.findall(allowed_text)):
        return "unsupported_citation"
    return None


def check_narration(candidate: str, draft: str, question: str, value, vault_tokens: set[str]) -> str | None:
    """The rewrite may say things differently but must keep every anchor and add no number, ID or file."""
    why = check_common(candidate, draft + " " + question, vault_tokens)
    if why:
        return why
    for tok in set(TOKEN_RE.findall(draft)):
        if tok not in candidate:
            return "dropped_placeholder"
    if ids(draft) - ids(candidate):
        return "dropped_id"
    for w in set(CAMEL_RE.findall(draft)) - BRAND_WORDS:
        if w not in candidate:
            return "dropped_term"
    fr = first_rupee(draft)
    if fr and first_rupee(candidate) != fr:
        return "amount_changed"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if _norm_num(str(value)) not in numbers(candidate) and _norm_num(f"{value:.2f}") not in numbers(candidate):
            return "value_missing"
    yn = _yn(YESNO_RE.match(draft))
    if yn and _yn(YESNO_RE.match(candidate)) != yn:     # Hinglish "Haan"/"Nahi" keeps the engine's Yes/No
        return "yes_no_changed"
    if "not_found" == value and not re.search(r"\b(not|no|don't|doesn't|isn't|won't|can't|cannot|nahi|nahin|koi\b.*\bnahi)\b", candidate, re.I):
        return "not_found_changed"
    return None


SMALLTALK_FACT_RE = re.compile(r"\b(?:guarantee[ds]?|promise[ds]?|approved|rejected|refund\w*|compensat\w*|coverage|covered|deadline|within|"
                               r"premium|discount|free of charge)\b", re.I)
SMALLTALK_LINK_RE = re.compile(r"https?:|www\.|@|\.com\b|\.in\b|\d|[\u20b9$]|\b(?:rs|inr)\b\.?", re.I)
SMALLTALK_PLAIN_RE = re.compile(r"[^\x20-\x7E\u2018\u2019\u201C\u201D\u2013\u2014]")


def check_smalltalk(text: str, kind: str) -> str | None:
    """The model may only word a social reply. It states no facts, figures, links or promises, stays short and plain, and for
    a greeting, a request for help or "who are you" it must offer help. Anything else falls back to the engine's fixed text."""
    t = re.sub(r"\s+", " ", text or "").strip()
    if not t:
        return "empty"
    if len(t) > 320:
        return "too_long"
    if SMALLTALK_LINK_RE.search(t):
        return "figures_or_links"
    if SMALLTALK_PLAIN_RE.search(t):
        return "not_plain_text"
    if BANNED_RE.search(t) or INJECTION_RE.search(t) or INJECTION_INPUT_RE.search(t):
        return "banned_content"
    if SMALLTALK_FACT_RE.search(t):
        return "states_a_fact"
    if len(re.findall(r"[.!?]+(?:\s|$)", t)) > 4:
        return "too_many_sentences"
    if kind in ("greeting", "help", "about") and "?" not in t:
        return "no_offer_to_help"
    return None

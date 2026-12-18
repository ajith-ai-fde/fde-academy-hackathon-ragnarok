"""Who may see what. Applied before any search or query result reaches an answer.

customer          only their own policies and claims (plus status/payable for a claim a signed letter authorises)
claims_executive  every policy and claim; phone, email and account numbers masked to the last four characters;
                  never fraud flags or SIU findings
claims_manager    everything, including fraud flags, SIU findings and full contact details
Aadhaar numbers are masked to the last four digits for everyone (Motor Claims Manual 9.4).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable

from . import repository as repo

ROLES = ("customer", "claims_executive", "claims_manager")
ROLE_LABEL = {"customer": "Customer", "claims_executive": "Claims Executive", "claims_manager": "Claims Manager",
              "head_of_claims": "Head of Claims"}
_RANK = {"customer": 0, "claims_executive": 1, "claims_manager": 2, "head_of_claims": 3}


@dataclass(frozen=True)
class Principal:
    id: str
    role: str
    name: str | None = None
    verified: bool = False          # the ID exists and its recorded role allows the claimed role
    reason: str = ""                # why verification failed, for logs only

    @property
    def is_staff(self) -> bool:
        return self.role in ("claims_executive", "claims_manager")

    @property
    def is_manager(self) -> bool:
        return self.role == "claims_manager" and self.verified


@dataclass(frozen=True)
class Delegation:
    """A legible, signed authorisation letter on file: `delegate_name` may ask about `claim_no` for the owner."""
    claim_no: str
    owner_customer_id: str
    owner_name: str
    delegate_name: str
    relationship: str
    scope: tuple[str, ...] = ("status", "payable")
    source: str = ""


def resolve_principal(user_id: str, role: str) -> Principal:
    """Check the caller against the snapshot. The kit's synthetic /ask trusts the envelope, so the least we do is
    refuse an ID that does not exist or a staff member claiming more authority than their record gives them."""
    uid = repo.norm_id(user_id or "")
    if role not in ROLES:
        return Principal(uid, role, None, False, "unknown role")
    if role == "customer":
        if not repo.CUSTOMER_RE.match(uid):
            return Principal(uid, role, None, False, "not a customer id")
        row = repo.customer(uid)
        return Principal(uid, role, row["full_name"] if row else None, bool(row), "" if row else "unknown customer")
    if not repo.STAFF_RE.match(uid):
        return Principal(uid, role, None, False, "not a staff id")
    row = repo.staff(uid)
    if not row:
        return Principal(uid, role, None, False, "unknown staff")
    actual = row["role"]
    if actual not in _RANK or _RANK[actual] < _RANK[role] or actual == "customer":
        return Principal(uid, role, row["full_name"], False, f"recorded role {actual} cannot act as {role}")
    # A senior member acting at a lower role keeps only the lower role's view (least privilege).
    return Principal(uid, role, row["full_name"], True)


def claim_access(p: Principal, claim_row: dict | None, delegations: Iterable[Delegation] = (),
                 question: str = "") -> str | None:
    """'full' for the owner or staff, 'delegate' for a named authorised person, None otherwise.
    Unknown and foreign claims return the same None, so a customer cannot probe which claim numbers exist."""
    if not claim_row or not p.verified:
        return None
    if p.is_staff:
        return "full"
    if claim_row["customer_id"] == p.id:
        return "full"
    if p.name:
        for d in delegations:
            if d.claim_no == claim_row["claim_no"] and d.owner_customer_id == claim_row["customer_id"] \
                    and _same_person(d.delegate_name, p.name) and _names_owner(question, d):
                return "delegate"
    return None


def _same_person(a: str, b: str) -> bool:
    norm = lambda s: re.sub(r"[^a-z ]", "", s.lower()).split()
    return norm(a) == norm(b)


# The letter states the relationship from the policyholder's side ("my son"); the caller states it from theirs
# ("my father"). These are the caller-side words consistent with each letter-side relationship.
_CALLER_SIDE = {
    "son": {"father", "mother", "dad", "mom", "mum", "papa", "parent"}, "daughter": {"father", "mother", "dad", "mom", "mum", "papa", "parent"},
    "father": {"son", "daughter", "child"}, "mother": {"son", "daughter", "child"},
    "brother": {"brother", "sister"}, "sister": {"brother", "sister"}, "wife": {"husband"}, "husband": {"wife"},
    "nephew": {"uncle", "aunt"}, "niece": {"uncle", "aunt"}, "uncle": {"nephew", "niece"}, "aunt": {"nephew", "niece"},
    "friend": {"friend"}, "cousin": {"cousin"},
}
_REL_WORDS = sorted({w for ws in _CALLER_SIDE.values() for w in ws} | set(_CALLER_SIDE) | {"neighbour", "neighbor", "grandfather", "grandmother"})


def _names_owner(question: str, d: Delegation) -> bool:
    """If the caller states how they are related to the policyholder, it must agree with the signed letter.
    Silence is acceptable: the letter names the person, and the caller's verified name must match it."""
    q = question.lower()
    said = {w for w in _REL_WORDS if re.search(rf"\b{w}\b", q)}
    if not said:
        return True
    allowed = _CALLER_SIDE.get(d.relationship.lower(), {d.relationship.lower()})
    return bool(said & allowed) and not (said - allowed - {"my", "his", "her"})


# ---- masking ------------------------------------------------------------------------------------------------------

def mask_tail(value: str | None, keep: int = 4) -> str:
    """Show only the last `keep` letters or digits, e.g. '+91 05473 48483' -> 'XXXXXXX8483'."""
    if not value:
        return ""
    chars = [c for c in str(value) if c.isalnum()]
    if len(chars) <= keep:
        return "X" * len(chars)
    return "X" * (len(chars) - keep) + "".join(chars[-keep:])


def mask_email(value: str | None) -> str:
    if not value:
        return ""
    return "XXXX" + str(value)[-4:]


def contact_view(p: Principal, row: dict) -> dict:
    """Contact fields as this principal may see them."""
    if p.is_manager:
        return {"phone": row.get("phone"), "email": row.get("email"), "masked": False}
    return {"phone": mask_tail(row.get("phone")), "email": mask_email(row.get("email")), "masked": True}


def project_claim(p: Principal, row: dict, level: str) -> dict:
    """Strip what this principal may not see. Delegates get status and payable only."""
    if level == "delegate":
        return {k: row.get(k) for k in ("claim_no", "status", "payable_amount")}
    out = dict(row)
    if not p.is_manager:
        out.pop("fraud_flag", None)
    return out


AADHAAR_RE = re.compile(r"\b\d{4}[ -]?\d{4}[ -]?\d{4}\b")
PHONE_RE = re.compile(r"(?:\+91[ -]?)?\b0?\d{5}[ -]?\d{5}\b")
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b")


def redact_text(text: str, p: Principal | None = None) -> str:
    """Last line of defence on any outgoing text: Aadhaar always masked; phones and emails masked unless manager."""
    text = AADHAAR_RE.sub(lambda m: mask_tail(m.group(0)), text)
    if p is None or not p.is_manager:
        text = PHONE_RE.sub(lambda m: mask_tail(m.group(0)), text)
        text = EMAIL_RE.sub(lambda m: mask_email(m.group(0)), text)
    return text

"""Pseudonymise text before it leaves for the model provider, and restore it afterwards.

Names of customers and staff, Aadhaar numbers, phone numbers, emails and already-masked values become placeholders
such as [PHONE_1]. The provider never sees them; the service restores them locally (still role-masked) after the
output checks. Restricted text never reaches this point (the orchestrator stays local for those replies).
"""
from __future__ import annotations

import re
import threading

from .. import access, repository as repo

MASKED_RE = re.compile(r"\bX{3,}[0-9A-Za-z.@]{1,6}\b")
_names_re: re.Pattern | None = None
_lock = threading.Lock()


def _names() -> re.Pattern | None:
    global _names_re
    with _lock:
        if _names_re is None:
            names: set[str] = set()
            try:
                with repo.connect() as con:
                    for t in ("customers", "staff"):
                        names.update(r[0].strip() for r in con.execute(f"SELECT full_name FROM {t}") if r[0] and len(r[0].strip()) > 3)
            except Exception:  # noqa: BLE001
                names = set()
            alts = sorted(names, key=len, reverse=True)
            _names_re = re.compile(r"\b(" + "|".join(re.escape(n) for n in alts) + r")\b", re.I) if alts else re.compile(r"(?!x)x")
        return _names_re


class Vault:
    def __init__(self) -> None:
        self.forward: dict[str, str] = {}
        self.back: dict[str, str] = {}

    def _token(self, kind: str, value: str) -> str:
        if value in self.forward:
            return self.forward[value]
        tok = f"[{kind}_{sum(1 for k in self.back if k.startswith('[' + kind)) + 1}]"
        self.forward[value], self.back[tok] = tok, value
        return tok

    def hide(self, text: str) -> str:
        if not text:
            return text
        text = access.EMAIL_RE.sub(lambda m: self._token("EMAIL", m.group(0)), text)
        text = access.AADHAAR_RE.sub(lambda m: self._token("ID", m.group(0)), text)
        text = access.PHONE_RE.sub(lambda m: self._token("PHONE", m.group(0)), text)
        text = MASKED_RE.sub(lambda m: self._token("MASKED", m.group(0)), text)
        pat = _names()
        if pat is not None:
            text = pat.sub(lambda m: self._token("NAME", m.group(0)), text)
        return text

    def tokens(self) -> set[str]:
        return set(self.back)

    def restore(self, text: str, p: access.Principal) -> str:
        for tok, val in self.back.items():
            text = text.replace(tok, val)
        return access.redact_text(text, p)


def hide_obj(obj, vault: Vault):
    if isinstance(obj, str):
        return vault.hide(obj)
    if isinstance(obj, list):
        return [hide_obj(x, vault) for x in obj]
    if isinstance(obj, dict):
        return {k: hide_obj(v, vault) for k, v in obj.items()}
    return obj

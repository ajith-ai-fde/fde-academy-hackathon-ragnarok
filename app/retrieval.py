"""Ranked evidence search over the clause-level index.

Pipeline (each stage can be switched off for measurement in eval/retrieve.py):
  1. normalise the query: lower-case, expand synonyms and Romanised Hindi (RC, flatbed, nil dep, kitna katega ...)
  2. eligibility filter: only accepted files, the caller's audience, never restricted units; drafts, proposed,
     withdrawn and lapsed units are kept out of final evidence
  3. BM25 over clause text plus locator and document title
  4. rerank: exact clause/locator mentions, wording version or policy start date in the question, authority rank
  5. follow links: "section 7.3" -> "1.14" -> "Annexure C" endorsements; "clause C4A of the wording"; circular chains
"""
from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass, field
from functools import lru_cache

from rank_bm25 import BM25Okapi

from . import config

TOKEN_RE = re.compile(r"[a-z0-9₹]+(?:[.-][a-z0-9]+)*")
STOP = set("a an the of to in on for and or is are was were be by with at as it its this that what which who how "
           "does do did can could may i my me we our you your their there from under after before any".split())

SYNONYMS = {
    "rc": "registration certificate", "flatbed": "towing tow truck flatbed carrier", "hauled": "towing towed",
    "tow": "towing", "towed": "towing", "recovery": "towing", "truck": "towing",
    "nil": "nil depreciation", "dep": "depreciation", "zd": "nil depreciation zero", "zero": "nil depreciation",
    "con": "consumables", "ep": "engine protect", "ncb": "no claim bonus", "bonus": "no claim bonus ncb",
    "slab": "no claim bonus ncb", "renewal": "no claim bonus renewal",
    "intimate": "intimate intimation report", "report": "intimate intimation report", "notify": "intimate intimation",
    "reporting": "intimate intimation", "deadline": "within hours days intimate", "mileage": "odometer",
    "kilometres": "odometer km", "km": "odometer", "digilocker": "digilocker registration certificate",
    "lost": "lost damaged held financier", "spoiler": "spoiler fibreglass", "bumper": "bumper plastic",
    "tyre": "tyres tubes batteries", "tyres": "tyres tubes batteries", "tire": "tyres", "battery": "batteries tyres tubes",
    "complaint": "complaint grievance", "grievance": "grievance complaint", "resolve": "resolves resolution",
    "approve": "approves approval authority", "authority": "approval authority approves", "ceiling": "limit approves",
    "photo": "photographs photo assessment", "photos": "photographs photo assessment", "photograph": "photographs",
    "survey": "survey surveyor physical", "night": "night-time 11 pm 5 am", "cashless": "cashless network garage",
    "garage": "garage network", "labour": "labour rate", "painting": "painting panel", "fax": "fax illegible",
    "hospitalisation": "hospitalisation", "deductible": "deductible compulsory", "excess": "deductible",
    "consumable": "consumables", "oil": "consumables engine oil coolant", "water": "water flood engine",
    "flood": "flood water rainfall", "rain": "rainfall flood", "rainfall": "rainfall flood", "tracked": "tracked change",
    "update": "update customer interval", "updates": "update customer interval", "legal": "legal action",
    "metro": "metro city", "electric": "electric", "ev": "electric",
    "procedure": "procedure sop standard operating", "sop": "sop standard operating procedure",
    "late": "late intimation referred", "route": "referred goes", "routed": "referred", "delay": "late referred",
    # Romanised Hindi
    "kitna": "how much", "katega": "deducted depreciation", "kat": "deducted", "mere": "my", "mera": "my",
    "pe": "on", "par": "on", "agar": "if", "hai": "is", "kya": "what", "kab": "when", "milega": "paid",
    "paisa": "amount", "gaadi": "car vehicle",
}

AUDIENCE = {  # who may receive a unit as evidence
    "wording": "all", "addon": "all", "rate_card": "all", "faq": "all", "brochure": "all", "grievance_policy": "all",
    "garage_register": "all", "manual": "all", "sop": "all", "circular": "all", "guideline": "all",
    "rate_table": "all", "labour_card": "all", "bulletin": "all", "memo": "all",
    "transcript": "staff", "email": "staff", "letter": "staff", "field_note": "staff", "chat": "staff",
    "recording": "staff", "fax": "staff", "siu": "manager", "audit": "manager",
}
NOT_EVIDENCE = {"draft", "proposed", "withdrawn", "lapsed", "superseded"}


def stem(t: str) -> str:
    """Tiny suffix stripper: costs/cost, depreciated/depreciation stay apart, but plurals and -ing/-ed fold."""
    if len(t) <= 4 or not t.isalpha():
        return t
    for suf in ("ies", "es", "s", "ing", "ed"):
        if t.endswith(suf) and len(t) - len(suf) >= 4:
            return t[: -len(suf)] + ("y" if suf == "ies" else "")
    return t


def tokenize(text: str) -> list[str]:
    return [stem(t) for t in TOKEN_RE.findall(text.lower().replace("₹", " ₹")) if t not in STOP]


def expand(tokens: list[str]) -> list[str]:
    out = list(tokens)
    for t in tokens:
        if t in SYNONYMS:
            out += [stem(x) for x in SYNONYMS[t].split()]
    return out


@dataclass
class Hit:
    chunk: dict
    score: float
    rank: int = 0
    via: str = "search"        # search | link
    reasons: list[str] = field(default_factory=list)

    @property
    def citation(self) -> str:
        return f"{self.chunk['file']}, {self.chunk['locator']}"


class Index:
    def __init__(self, data: dict):
        self.data = data
        self.chunks = data["chunks"]
        self.fingerprint = data["fingerprint"]
        self.use_titles = True
        self._docs = [tokenize(f"{c['locator']} {c['text']} {c['file'].replace('_', ' ')} {c.get('doc_title', '')}")
                      for c in self.chunks]
        self.bm25 = BM25Okapi(self._docs) if self._docs else None
        self.by_file: dict[str, list[int]] = {}
        for i, c in enumerate(self.chunks):
            self.by_file.setdefault(c["file"], []).append(i)

    def chunk(self, file: str, locator: str) -> dict | None:
        for i in self.by_file.get(file, []):
            if self.chunks[i]["locator"].lower() == locator.lower():
                return self.chunks[i]
        return None

    def file_record(self, name: str) -> dict | None:
        return next((f for f in self.data["files"] if f["file"] == name), None)

    def files_of_type(self, doc_type: str) -> list[dict]:
        return [f for f in self.data["files"] if f["doc_type"] == doc_type]


_lock = threading.Lock()
_index: Index | None = None


def load(force: bool = False) -> Index:
    """Load INDEX_DIR/index.json, building it first when missing or when the documents or database changed."""
    global _index
    with _lock:
        if _index is not None and not force:
            return _index
        path = config.index_dir() / "index.json"
        data = None
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            if not _still_valid(data):
                data = None
        if data is None:
            from .ingest import manifest
            data = manifest.build()
        _index = Index(data)
        return _index


def _still_valid(data: dict) -> bool:
    """Cheap staleness check: same file list and sizes as when the index was built."""
    root = config.documents_dir()
    try:
        on_disk = {p.relative_to(root).as_posix(): p.stat().st_size for p in root.rglob("*") if p.is_file()}
    except FileNotFoundError:
        return False
    built = {f["path"]: f["bytes"] for f in data.get("files", [])}
    if on_disk != built:
        return False
    want = data.get("db_sha256")
    if want:
        import hashlib
        try:
            if hashlib.sha256(config.db_path().read_bytes()).hexdigest() != want:
                return False
        except FileNotFoundError:
            return False
    return True


def eligible(c: dict, role: str, *, allow_status: bool = False) -> bool:
    if c["outcome"] != "accepted" or c.get("visibility") == "restricted":
        return False
    aud = AUDIENCE.get(c["doc_type"], "none")
    if aud == "none" or (aud == "staff" and role == "customer") or (aud == "manager" and role != "claims_manager"):
        return False
    if not allow_status and c.get("status") in NOT_EVIDENCE:
        return False
    return True


VERSION_RE = re.compile(r"\b(?:version|wording|v)\s*([345])\b", re.I)
CLAUSE_RE = re.compile(r"\b(?:clause|section|annexure|schedule|paragraph|endorsement)\s+([A-Z]?-?\d+(?:\.\d+)?[A-Z]?|[A-E])\b", re.I)


def search(query: str, role: str = "claims_executive", k: int = 5, *, synonyms: bool = True, filters: bool = True,
           rerank: bool = True, links: bool = True, version: str | None = None, doc_types: set[str] | None = None,
           index: Index | None = None) -> list[Hit]:
    ix = index or load()
    if not ix.bm25:
        return []
    q = tokenize(query)
    qx = expand(q) if synonyms else q
    scores = ix.bm25.get_scores(qx)
    if version is None:
        m = VERSION_RE.search(query)
        version = f"v{m.group(1)}" if m else None
    cands = []
    for i, s in enumerate(scores):
        c = ix.chunks[i]
        if filters and not eligible(c, role):
            continue
        if not filters and c["outcome"] not in ("accepted", "quarantined"):
            continue
        if doc_types and c["doc_type"] not in doc_types:
            continue
        if s <= 0:
            continue
        reasons = []
        if rerank:
            if version and c.get("version") == version and c["doc_type"] == "wording":
                s *= 1.6
                reasons.append(f"wording {version}")
            elif version and c["doc_type"] == "wording" and c.get("version") != version:
                s *= 0.6
            for cm in CLAUSE_RE.finditer(query):
                if c["locator"].lower().endswith(cm.group(1).lower()):
                    s *= 1.5
                    reasons.append(f"named {cm.group(1)}")
            s *= {1: 1.3, 2: 1.2, 3: 1.1, 4: 1.0, 5: 0.8}.get(c["authority"], 0.9)
            if c["doc_type"] in ("faq", "brochure", "email", "transcript"):
                s *= 0.7
            if c["locator"] == "title":
                s *= 0.5
        cands.append(Hit(c, float(s), reasons=reasons))
    cands.sort(key=lambda h: (-h.score, h.chunk["id"]))
    top = cands[:k]
    for r, h in enumerate(top, 1):
        h.rank = r
    if links:
        top += follow_links(top, role, ix)
    return top


LINK_RES = [
    (re.compile(r"\b(?:section|sections|manual)\s+(\d{1,2}\.\d{1,2})", re.I), "manual"),
    (re.compile(r"\bdefinition\s+(\d{1,2}\.\d{1,2})", re.I), "manual"),
    (re.compile(r"\((\d{1,2}\.\d{1,2})\)"), "manual"),
    (re.compile(r"\bAnnexure C\b"), "endorsements"),
    (re.compile(r"\bclause\s+([A-G]\d{1,2}A?)\b"), "wording"),
    (re.compile(r"\bSOP section\s+(\d+)", re.I), "sop"),
    (re.compile(r"circular LS/CL/(\d{4})/(\d+)", re.I), "circular"),
]


def follow_links(hits: list[Hit], role: str, ix: Index, limit: int = 32) -> list[Hit]:
    """Follow cross-references from the top hits to closure, with cycle detection and a node bound.
    Historical nodes (withdrawn, proposed) are traversed so a chain can be explained, but are marked."""
    seen = {h.chunk["id"] for h in hits}
    queue = list(hits)
    out: list[Hit] = []
    while queue and len(out) < limit:
        h = queue.pop(0)
        text = h.chunk["text"]
        for rx, kind in LINK_RES:
            for m in rx.finditer(text):
                targets = []
                if kind == "manual":
                    targets = [c for c in (ix.chunk(_manual_file(ix), f"section {m.group(1)}"),) if c]
                elif kind == "endorsements" and h.chunk["doc_type"] == "manual":
                    sec = h.chunk["locator"].replace("section ", "")
                    targets = [c for c in ix.chunks if c.get("endorsement") and c.get("amends") == sec]
                elif kind == "wording" and h.chunk["doc_type"] in ("wording", "addon", "manual"):
                    f = h.chunk["file"] if h.chunk["doc_type"] == "wording" else None
                    if f:
                        targets = [c for c in (ix.chunk(f, f"clause {m.group(1)}"),) if c]
                elif kind == "sop":
                    targets = [c for c in (ix.chunk("04_Claims_Desk_SOP.docx", f"section {m.group(1)}"),) if c]
                elif kind == "circular":
                    no = f"{m.group(1)}/{int(m.group(2)):02d}"
                    targets = [c for c in ix.chunks if c.get("circular_no") == no]
                for c in targets:
                    if c["id"] in seen or not eligible(c, role, allow_status=True):
                        continue
                    seen.add(c["id"])
                    nh = Hit(c, h.score * 0.5, via="link", reasons=[f"linked from {h.citation}"])
                    out.append(nh)
                    queue.append(nh)
    return out


@lru_cache(maxsize=1)
def _manual_name() -> str:
    return "16_Motor_Claims_Manual_2026.pdf"


def _manual_file(ix: Index) -> str:
    m = ix.files_of_type("manual")
    return m[0]["file"] if m else _manual_name()

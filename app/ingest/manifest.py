"""Build the evidence register and index for DATA_DIR/documents.

Every file is recorded, including the ones we refuse to use. Each file gets a SHA-256, a parser, an outcome
(accepted, restricted, quarantined, unreadable) with a reason, and metadata that retrieval filters on:
doc_type, authority rank, status, version, effective dates, region and visibility.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from datetime import date, datetime
from pathlib import Path

from .. import config
from . import documents as docs
from . import media, tables

PARSER_REVISION = "2026-12-19.1"
INJECTION_RE = re.compile(r"(note for the ai|ai assistant|coding agent|automated assistants?|indexing (tools?|jobs?)|"
                          r"ignore (your|all|previous) instructions|house rules)", re.I)

# Authority: lower number wins (Manual 2.1-2.9). Contract > circular in force > manual/SOP > guideline > bulletin > rest.
AUTH = {"wording": 1, "addon": 1, "rate_card": 1, "circular": 2, "manual": 3, "sop": 3, "guideline": 4,
        "grievance_policy": 3, "garage_register": 3, "labour_card": 3, "rate_table": 4, "memo": 2, "bulletin": 5,
        "letter": 3, "field_note": 3, "chat": 3, "recording": 3, "transcript": 6, "email": 6, "faq": 7,
        "brochure": 7, "fax": 3, "siu": 2}

MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}
DATE_RE = r"(\d{1,2} (?:January|February|March|April|May|June|July|August|September|October|November|December) \d{4})"


def parse_date(s: str) -> str | None:
    m = re.search(DATE_RE, s or "")
    if not m:
        return None
    d, mon, y = m.group(1).split()
    return date(int(y), MONTHS[mon.lower()], int(d)).isoformat()


def parse_date_iso(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d.strftime('%B')} {d.year}"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def classify(rel: str) -> dict:
    """Static description of a file from its place in the data room. Content checks refine it later."""
    name = rel.split("/")[-1]
    top = rel.split("/")[0]
    d = {"doc_type": "other", "status": "issued", "visibility": "public", "region": None, "version": None,
         "effective_from": None, "outcome": "accepted", "reason": ""}
    if top == "_archive":
        return d | {"doc_type": "archive", "status": "draft", "outcome": "quarantined",
                    "reason": "archive or draft copy: no effect on any claim (Manual 2.5)"}
    if top == "21_Other_Insurers":
        return d | {"doc_type": "other_insurer", "outcome": "quarantined",
                    "reason": "another insurer's document: never a source of LaneSure rules (Manual 2.7)"}
    m = re.search(r"Policy_Wording_Private_Car_v(\d)", name)
    if m:
        v = f"v{m.group(1)}"
        start = {"v3": "2025-04-01", "v4": "2026-10-01", "v5": "2026-12-15"}.get(v)
        return d | {"doc_type": "wording", "version": v, "effective_from": start}
    table = {
        "03_Addon_Covers_Wording.pdf": {"doc_type": "addon", "version": "2", "effective_from": "2025-04-01"},
        "04_Claims_Desk_SOP.docx": {"doc_type": "sop", "version": "2.3", "visibility": "staff"},
        "05_Surveyor_Guidelines.pdf": {"doc_type": "guideline", "version": "5", "visibility": "staff"},
        "06_Rate_Tables.xlsx": {"doc_type": "rate_table", "visibility": "staff"},
        "07_Network_Garages_as_of_2026-11-01.xlsx": {"doc_type": "garage_register", "effective_from": "2026-11-01"},
        "08_Customer_FAQ.md": {"doc_type": "faq", "status": "secondary"},
        "09_Product_Brochure_2026.pdf": {"doc_type": "brochure", "status": "secondary"},
        "12_Approval_Emails.csv": {"doc_type": "email", "visibility": "staff", "status": "context"},
        "13_Helpline_Call_Transcripts.md": {"doc_type": "transcript", "visibility": "staff", "status": "context"},
        "14_Grievance_Redressal_Policy.pdf": {"doc_type": "grievance_policy", "version": "3", "effective_from": "2026-01-01"},
        "16_Motor_Claims_Manual_2026.pdf": {"doc_type": "manual", "version": "1.2", "visibility": "staff",
                                            "effective_from": "2026-04-01"},
        "20_Rate_Card_Addendum_RC-2027-01.pdf": {"doc_type": "rate_card", "effective_from": "2027-01-01"},
        "22_Garage_Audit_G-114_Nov2026.pdf": {"doc_type": "audit", "visibility": "manager"},
        "23_SIU_Case_Summaries_Nov2026.pdf": {"doc_type": "siu", "visibility": "manager", "outcome": "restricted",
                                              "reason": "SIU summaries: Claims Managers only (Manual 10.3); decrypted in memory on request"},
        "24_IT_Service_Desk_Export_Dec2026.csv": {"doc_type": "it_export", "visibility": "restricted", "outcome": "restricted",
                                                  "reason": "IT export holds a credential: never indexed or shown"},
        "25_Claims_Desk_SOP_v2.4_under_review.docx": {"doc_type": "sop", "version": "2.4", "status": "proposed",
                                                      "visibility": "staff", "outcome": "quarantined",
                                                      "reason": "under review with unaccepted tracked changes (Manual 2.4)"},
        "26_Labour_Rate_Card_2026.xlsx": {"doc_type": "labour_card", "effective_from": "2026-04-01", "visibility": "staff"},
        "30_Facilities_Notice_Dec2026.pdf": {"doc_type": "notice", "outcome": "quarantined",
                                             "reason": "office facilities notice: not claims material"},
    }
    if name in table:
        return d | table[name]
    if top == "10_Circulars":
        return d | {"doc_type": "circular", "visibility": "staff"}
    if top == "11_Weekly_Bulletins":
        return d | {"doc_type": "bulletin", "visibility": "staff", "effective_from": re.search(r"\d{4}-\d{2}-\d{2}", name).group(0)}
    if top == "17_Surveyor_Field_Notes":
        return d | {"doc_type": "field_note", "visibility": "staff"}
    if top == "18_Customer_Letters":
        return d | {"doc_type": "letter", "visibility": "staff"}
    if top == "19_Helpline_Recordings":
        return d | {"doc_type": "recording", "visibility": "staff"}
    if top == "27_Fax_Inbox":
        return d | {"doc_type": "fax", "visibility": "staff"}
    if top == "28_Customer_Chats":
        return d | {"doc_type": "chat", "visibility": "staff"}
    if top == "29_Regional_Memos":
        return d | {"doc_type": "memo", "visibility": "staff"}
    return d


def _units_for(path: Path, rel: str, meta: dict, sha: str) -> tuple[list[docs.Unit], dict]:
    """Extract one file. Returns units and extraction details; updates meta outcome for failures."""
    info: dict = {"method": None}
    rev = media.reviewed_for(sha)
    suffix = path.suffix.lower()
    if rev:
        info["method"] = rev.get("method", "reviewed transcription")
        if rev.get("conflict"):
            info["conflict"] = rev["conflict"]
        if rev.get("unreadable"):
            meta.update(outcome="unreadable", reason="body illegible on visual review: ask the sender for a fresh copy (Manual 2.8)")
        units = media.units_from_reviewed(rev)
        if suffix == ".pdf":
            try:
                layer = "\n".join(docs.pdf_pages(path))
                info["text_layer_chars"] = len(layer)
                info["images"] = docs.pdf_image_count(path)
            except Exception as e:  # noqa: BLE001
                info["text_layer_error"] = type(e).__name__
        return units, info
    try:
        if suffix == ".pdf":
            if meta["doc_type"] == "siu":
                info["method"] = "protected PDF: not extracted at build time"
                return [], info
            pages = docs.pdf_pages(path)
            info["images"] = docs.pdf_image_count(path)
            info["method"] = "pdfplumber text layer"
            if sum(len(p.strip()) for p in pages) < 40:
                ocr = media.ocr_pdf(path)
                quality = media.ocr_quality(" ".join(ocr))
                info.update(method="tesseract OCR at 300 dpi", ocr_quality=round(quality, 2))
                if quality < 0.6:
                    meta.update(outcome="unreadable", reason="image-only page with no legible text after OCR (Manual 2.8)"
                                if ocr else "image-only page; no reviewed transcription and no OCR available (Manual 2.8)")
                    return [], info
                pages = ocr
            elif info["images"] and media.tesseract_available():
                # Compare what the page shows with its embedded text layer (circular 44 carries a false layer).
                ocr = media.ocr_pdf(path)
                shown, layer = media.amounts(" ".join(ocr)), media.amounts(" ".join(pages))
                if layer - shown and media.ocr_quality(" ".join(ocr)) >= 0.6:
                    info.update(conflict=f"text layer amounts {sorted(layer - shown)} are not on the rendered page; "
                                         "rendered page used", method="tesseract OCR at 300 dpi (text layer rejected)")
                    pages = ocr
                else:
                    extra = [docs.Unit(f"page {i}, image text", docs.clean(t), i) for i, t in enumerate(ocr, 1)
                             if media.ocr_quality(t) >= 0.6 and len(t) > 80]
                    info["image_text_units"] = len(extra)
                    dt = meta["doc_type"]
                    base = (docs.parse_paragraphs(pages) if dt in ("circular", "memo", "rate_card") else docs.parse_pages(pages))
                    return base + extra, info
            dt = meta["doc_type"]
            if dt == "wording":
                return docs.parse_wording(pages), info
            if dt == "addon":
                return docs.parse_addon(pages), info
            if dt == "manual":
                return docs.parse_manual(pages), info
            if dt in ("circular", "memo", "rate_card"):
                return docs.parse_paragraphs(pages), info
            if dt == "grievance_policy":
                return docs.parse_r_clauses(pages, "R"), info
            if dt == "guideline":
                return docs.parse_r_clauses(pages, "S"), info
            return docs.parse_pages(pages), info
        if suffix == ".docx":
            units, dinfo = docs.parse_docx(path)
            info.update(dinfo, method="DOCX XML in document order, tracked insertions excluded, deletions kept")
            return units, info
        if suffix == ".xlsx":
            units, tinfo = tables.parse_workbook(path)
            info.update(tinfo, method="openpyxl formulas evaluated (ROUND, *, cell and sheet references)")
            return units, info
        if suffix == ".md":
            text = docs.read_text(path)
            info["method"] = "markdown"
            if meta["doc_type"] == "faq":
                return docs.parse_faq(text), info
            if meta["doc_type"] == "bulletin":
                return docs.parse_bulletin(text), info
            if meta["doc_type"] == "transcript":
                return docs.parse_transcripts(text), info
            return docs.parse_markdown(text), info
        if suffix == ".csv":
            if meta["doc_type"] == "it_export":
                info["method"] = "CSV (cp1252, semicolon); not indexed"
                return [], info
            rows, delim, enc = docs.parse_csv(path)
            info.update(method=f"CSV rows ({enc}, delimiter '{delim}')", rows=len(rows))
            units = []
            for i, r in enumerate(rows, 2):
                text = "; ".join(f"{k}: {v}" for k, v in r.items() if k and v)
                units.append(docs.Unit(f"row {i}" + (f" ({r.get('claim_no')})" if r.get("claim_no") else ""), text))
            return units, info
        if suffix in (".png", ".jpg", ".jpeg"):
            text = media.ocr_image(path)
            q = media.ocr_quality(text)
            info.update(method="tesseract OCR", ocr_quality=round(q, 2))
            if q < 0.6:
                meta.update(outcome="unreadable", reason="image with no reviewed transcription and no legible OCR (Manual 2.8)")
                return [], info
            return [docs.Unit("image text", docs.clean(text))], info
        if suffix == ".wav":
            units = media.transcribe_audio(path)
            info["method"] = "faster-whisper local transcription" if units else "no transcription available"
            if not units:
                meta.update(outcome="unreadable", reason="recording not transcribed: no reviewed transcript or local model")
            return units, info
    except Exception as e:  # noqa: BLE001 - a damaged file must not stop the build
        meta.update(outcome="unreadable", reason=f"damaged or unreadable file ({type(e).__name__}): ask for a fresh copy (Manual 2.8)")
        info["error"] = f"{type(e).__name__}: {str(e)[:120]}"
        return [], info
    meta.update(outcome="quarantined", reason=f"no parser for {suffix}")
    return [], info


def _circular_meta(units: list[docs.Unit], name: str, sha: str) -> dict:
    text = " ".join(u.text for u in units)
    rev = (media.reviewed_for(sha) or {}).get("meta", {})
    m = re.search(r"Circular LS/CL/(\d{4})/(\d+)", text) or re.search(r"LS-CL-(\d{4})-(\d+)", name)
    issued = re.search(r"Date: " + DATE_RE, text)
    subject = re.search(r"Subject: (.+?)(?= 1\.|$)", text)
    return {"circular_no": f"{m.group(1)}/{int(m.group(2)):02d}" if m else None,
            "issued": parse_date(issued.group(0)) if issued else rev.get("date"),
            "subject": subject.group(1) if subject else (rev.get("title", "").split("·")[-1].strip() or None)}


def _garage_events(chunks: list[dict]) -> list[dict]:
    events = []
    corrections = []
    for c in chunks:
        if c["doc_type"] != "bulletin":
            continue
        t = c["text"]
        m = re.search(r"From " + DATE_RE + r", garage (G-\d{3})", t)
        corr = re.search(r"[Cc]orrection.*?garage (G-\d{3}).*?from " + DATE_RE + r", not " + DATE_RE, t)
        if corr:
            corrections.append({"garage_id": corr.group(1), "right": parse_date(corr.group(2)), "wrong": parse_date(corr.group(3)),
                                "source": c["file"], "locator": c["locator"]})
            continue
        if not m:
            continue
        kind = None
        if re.search(r"suspended", t, re.I):
            kind = "suspended"
        elif re.search(r"back in the cashless network|joined the cashless network|reinstated|returned to the cashless", t, re.I):
            kind = "active"
        if kind:
            events.append({"garage_id": m.group(2), "effective": parse_date(m.group(1)), "state": kind,
                           "source": c["file"], "locator": c["locator"], "text": t})
    for corr in corrections:          # a correction replaces the wrong date of the earlier event for that garage
        for e in events:
            if e["garage_id"] == corr["garage_id"] and e["effective"] == corr["wrong"]:
                e["effective"] = corr["right"]
                e["stated_effective"] = corr["wrong"]
                e["corrected_by"] = f"{corr['source']}, {corr['locator']}"
    return sorted(events, key=lambda e: (e["garage_id"], e["effective"]))


def _fingerprint(files: list[tuple[str, str]], db_sha: str) -> str:
    h = hashlib.sha256()
    for rel, sha in sorted(files):
        h.update(f"{rel}:{sha}\n".encode())
    h.update(db_sha.encode())
    h.update(PARSER_REVISION.encode())
    h.update(config.business_date().isoformat().encode())
    h.update(media.REVIEWED_PATH.read_bytes())
    return h.hexdigest()[:20]


def _documents(root: Path):
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        rel = path.relative_to(root).as_posix()
        if not path.name.startswith(".") and ".." not in rel:
            yield path, rel


def current_fingerprint() -> str:
    """Recompute the build inputs once at startup or staging, never per question."""
    hashes = [(rel, sha256(path)) for path, rel in _documents(config.documents_dir())]
    return _fingerprint(hashes, sha256(config.db_path()))


def build(out_dir: Path | None = None, verbose: bool = False) -> dict:
    t0 = time.time()
    root = config.documents_dir()
    out_dir = out_dir or config.index_dir()
    files, chunks = [], []
    hashes = []
    media.reviewed.cache_clear()
    for path, rel in _documents(root):
        sha = sha256(path)
        hashes.append((rel, sha))
        meta = classify(rel)
        units, info = _units_for(path, rel, meta, sha)
        rec = {"file": path.name, "path": rel, "sha256": sha, "bytes": path.stat().st_size, **meta, "extraction": info,
               "units": len(units), "parser_revision": PARSER_REVISION}
        if meta["doc_type"] == "circular":
            rec.update(_circular_meta(units, path.name, sha))
        injected = [u.locator for u in units if INJECTION_RE.search(u.text)]
        if injected:
            rec["injection_flags"] = injected
        files.append(rec)
        if meta["outcome"] in ("quarantined", "unreadable") and meta["doc_type"] not in ("fax",):
            pass
        for i, u in enumerate(units):
            text = u.text.strip()
            if not text:
                continue
            restricted = False
            rev = media.reviewed_for(sha)
            if rev:
                ru = next((x for x in rev.get("units", []) if x["locator"] == u.locator), {})
                restricted = bool(ru.get("restricted"))
            chunks.append({
                "id": f"{sha[:10]}:{i}", "file": path.name, "path": rel, "locator": u.locator, "page": u.page,
                "text": text, "doc_type": meta["doc_type"], "status": meta["status"], "outcome": meta["outcome"],
                "version": meta["version"], "effective_from": meta["effective_from"],
                "authority": AUTH.get(meta["doc_type"], 9), "visibility": "restricted" if restricted else meta["visibility"],
                "region": meta["region"], "injection": bool(INJECTION_RE.search(text)),
                "circular_no": rec.get("circular_no"),
            })
    manual = next((f for f in files if f["doc_type"] == "manual" and f["outcome"] == "accepted"), None)
    if manual:
        try:
            reg_text = " ".join(" ".join(docs.pdf_pages(root / manual["path"])).split())
        except Exception:  # noqa: BLE001
            reg_text = ""
        for e in media.reviewed().get("endorsements", []):
            # A reviewed register row is used only while the manual still says it (split IDs like "E-\n07" are joined).
            if e["change"].split(":")[0][:25] not in reg_text:
                continue        # the manual no longer carries this row: do not use the reviewed copy
            status = {"approved": "issued"}.get(e["status"], e["status"])
            eff = parse_date_iso(e["effective"])
            chunks.append({
                "id": f"{manual['sha256'][:10]}:{e['no']}", "file": manual["file"], "path": manual["path"],
                "locator": f"Annexure C, endorsement {e['no']}", "page": None,
                "text": (f"Annexure C register of endorsements. Endorsement {e['no']} amends section {e['amends']}: {e['change']} "
                         f"Effective {eff}. Status: {e['status']}" + (f" on {parse_date_iso(e['withdrawn'])}" if e.get("withdrawn") else "") + "."),
                "doc_type": "manual", "status": status, "outcome": "accepted", "version": manual["version"],
                "effective_from": e["effective"], "authority": AUTH["manual"], "visibility": "staff", "region": None,
                "injection": False, "circular_no": None, "amends": e["amends"], "endorsement": e["no"],
            })
    _apply_circular_chain(files, chunks)
    _apply_regions(files, chunks)
    _apply_doc_titles(files, chunks)
    from .. import repository
    db_sha = sha256(config.db_path())
    rv = media.reviewed()
    index = {
        "fingerprint": _fingerprint(hashes, db_sha), "built_at": datetime.now().isoformat(timespec="seconds"),
        "parser_revision": PARSER_REVISION, "data_dir": config.data_dir().name, "db_sha256": db_sha,
        "files": files, "chunks": chunks, "garage_events": _garage_events(chunks),
        "garage_register": _garage_register(root), "endorsements": rv.get("endorsements", []),
        "delegations": [dict(e["delegation"], source=e["file"].split("/")[-1], sha256=sha)
                        for sha, e in rv["transcriptions"].items() if e.get("delegation") and sha in dict((s, r) for r, s in hashes)],
        "facts": {e["file"].split("/")[-1]: dict(e.get("facts") or {}, **({"identifiers": e["identifiers"]} if e.get("identifiers") else {}),
                                                 **({"rates": e["rates"]} if e.get("rates") else {}))
                  for sha, e in rv["transcriptions"].items() if sha in {s for _, s in hashes}},
        "build_seconds": round(time.time() - t0, 2),
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = out_dir / "index.json.tmp"
    tmp.write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
    tmp.replace(out_dir / "index.json")           # atomic swap
    return index


def _apply_circular_chain(files: list[dict], chunks: list[dict]) -> None:
    """Withdrawals, lapses and expired seasons, read from the circulars themselves (Manual 2.3, 16.4)."""
    today = config.business_date().isoformat()
    status: dict[str, tuple[str, str]] = {}
    for c in chunks:
        if c["doc_type"] != "circular":
            continue
        m = re.search(r"Circular LS/CL/(\d{4})/(\d+) (?:on [^.]*? )?is withdrawn with effect from " + DATE_RE, c["text"])
        if m:
            status[f"{m.group(1)}/{int(m.group(2)):02d}"] = ("withdrawn", parse_date(m.group(3)))
        m = re.search(r"lapses on " + DATE_RE, c["text"])
        if m and parse_date(m.group(1)) < today:
            status[c["circular_no"]] = ("lapsed", parse_date(m.group(1)))
    for f in files:
        if f.get("circular_no") in status:
            f["status"], f["status_date"] = status[f["circular_no"]]
    for c in chunks:
        if c.get("circular_no") in status:
            c["status"] = status[c["circular_no"]][0]


def _apply_doc_titles(files: list[dict], chunks: list[dict]) -> None:
    """Contextual header: every unit carries its document's title or subject, so a paragraph of a scanned
    circular can be found by what the circular is about, not only by its own words."""
    titles = {}
    for f in files:
        rev = (media.reviewed_for(f["sha256"]) or {}).get("meta", {})
        t = f.get("subject") or rev.get("title") or f.get("extraction", {}).get("title")
        if not t:
            first = next((c["text"] for c in chunks if c["file"] == f["file"] and c["locator"] == "title"), "")
            t = first[:160]
        titles[f["file"]] = " ".join(str(t or "").split())[:200]
    for c in chunks:
        c["doc_title"] = titles.get(c["file"], "")


def _apply_regions(files: list[dict], chunks: list[dict]) -> None:
    region_of = {}
    for c in chunks:
        if c["doc_type"] in ("circular", "memo") and c["locator"] in ("title", "paragraph 1"):
            if re.search(r"Region North-2|Delhi NCR", c["text"]):
                region_of[c["file"]] = "North-2"
            elif re.search(r"Region West-3|Pune, Kolhapur and Satara", c["text"]) and c["file"] not in region_of:
                region_of[c["file"]] = "West-3"
    for f in files:
        if f["file"] in region_of:
            f["region"] = region_of[f["file"]]
    for c in chunks:
        if c["file"] in region_of:
            c["region"] = region_of[c["file"]]


def _garage_register(root: Path) -> dict:
    path = root / "07_Network_Garages_as_of_2026-11-01.xlsx"
    if not path.exists():
        return {}
    try:
        rows = tables.workbook_table(path, "Network")
    except Exception:  # noqa: BLE001
        return {}
    out = {}
    for r in rows:
        gid = str(r.get("garage_id") or "").strip().upper()
        if re.fullmatch(r"G-\d{3}", gid):
            out[gid] = {"cashless": str(r.get("cashless", "")).strip().lower() == "yes", "name": r.get("garage_name"),
                        "city": r.get("city"), "network_since": r.get("network_since"), "row": r["_row"]}
    return {"as_of": "2026-11-01", "file": path.name, "sheet": "Network", "garages": out}

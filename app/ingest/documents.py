"""Parsers that turn one file into clause-level units: (locator, text, page).

The splitting follows each document's own numbering so a citation names the clause that decides an answer:
wording clauses A1..G3 and Schedules, add-on N1..P2, manual sections 1.1..17.3, circular paragraphs, SOP sections,
FAQ questions, bulletin items, call transcripts and spreadsheet rows.
"""
from __future__ import annotations

import csv
import io
import logging
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET

logging.getLogger("pdfminer").setLevel(logging.ERROR)
logging.getLogger("pypdf").setLevel(logging.ERROR)

FOOTER_RE = re.compile(r"(Fictional document created for the RAGnar.k hackathon\.?.*$|LaneSure General Insurance is not a real"
                       r" company\.?|Page \d+ of \d+)", re.I | re.M)


@dataclass
class Unit:
    locator: str
    text: str
    page: int | None = None
    parent: str = ""


def clean(text: str) -> str:
    text = FOOTER_RE.sub("", text or "")
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


# ---- PDF ----------------------------------------------------------------------------------------------------------

def pdf_pages(path: Path, password: str | None = None) -> list[str]:
    import pdfplumber
    with pdfplumber.open(str(path), password=password or "") as pdf:
        return [pg.extract_text() or "" for pg in pdf.pages]


def pdf_image_count(path: Path) -> int:
    import pdfplumber
    with pdfplumber.open(str(path)) as pdf:
        return sum(len(pg.images) for pg in pdf.pages)


def split_numbered(pages: list[str], pattern: str, label: str = "clause", heading_re: str | None = None,
                   keep_preamble: bool = True) -> list[Unit]:
    """Split page text at lines that start with a clause ID. Continuation lines join the open clause.
    A line that starts with a dagger is a footnote and joins the clause that carries the dagger."""
    rx = re.compile(pattern)
    hrx = re.compile(heading_re) if heading_re else None
    units: list[Unit] = []
    cur: Unit | None = None
    parent = ""
    preamble: list[str] = []
    for pno, page in enumerate(pages, 1):
        for line in clean(page).splitlines():
            s = line.strip()
            if not s:
                continue
            if s.startswith("†"):
                owner = next((u for u in reversed(units) if "†" in u.text), cur)
                if owner:
                    owner.text += "\n" + s
                continue
            if hrx and hrx.match(s):
                parent = s
                if cur:
                    units.append(cur)
                cur = None
                if s.lower().startswith("schedule"):
                    cur = Unit(s.split(":")[0].strip(), s, pno, parent)
                continue
            m = rx.match(s)
            if m:
                if cur:
                    units.append(cur)
                cid = m.group(1)
                cur = Unit(f"{label} {cid}" if label else cid, s, pno, parent)
            elif cur:
                cur.text += " " + s if not cur.locator.lower().startswith("schedule") else "\n" + s
            else:
                preamble.append(s)
    if cur:
        units.append(cur)
    if keep_preamble and preamble:
        units.insert(0, Unit("title", " ".join(preamble)[:1500], 1))
    for u in units:
        if u.parent and not u.text.startswith(u.parent):
            u.text = f"{u.parent}. {u.text}"
    return units


def parse_wording(pages: list[str]) -> list[Unit]:
    return split_numbered(pages, r"^([A-G]\d{1,2}A?)\s", "clause",
                          heading_re=r"^(Part [A-G]\.|Schedule [A-C]:)")


def parse_addon(pages: list[str]) -> list[Unit]:
    return split_numbered(pages, r"^([NKP]\d)\s", "clause", heading_re=r"^.*add-on \(code [A-Z]+\)$")


def parse_manual(pages: list[str]) -> list[Unit]:
    units = split_numbered(pages, r"^(\d{1,2}\.\d{1,2})\s", "section",
                           heading_re=r"^(\d{1,2}\. [A-Z][^.]*$|Annexure [A-E]:)")
    out = []
    for u in units:
        if u.locator.startswith("section") and "Annexure" in u.parent:
            continue     # annexure tables are handled by the reviewed register and the tier table below
        out.append(u)
    joined = "\n".join(clean(p) for p in pages)
    m = re.search(r"Annexure E:.*?(?=Annexure C:|$)", joined, re.S)
    if m:
        out.append(Unit("Annexure E", m.group(0)[:3000], None, "Annexure E"))
    m = re.search(r"Annexure B: Worked situations(.*?)(?=Annexure D:|$)", joined, re.S)
    if m:
        for sm in re.finditer(r"Situation ([A-E])\n(.*?)(?=Situation [A-E]\n|$)", m.group(1), re.S):
            out.append(Unit(f"Annexure B, situation {sm.group(1)}", "Worked situation. " + " ".join(sm.group(2).split())))
    m = re.search(r"Annexure D: Questions the desk asks most(.*?)(?=Annexure E:|$)", joined, re.S)
    if m:
        for i, qm in enumerate(re.finditer(r"Q\. (.*?)\nA\. (.*?)(?=\nQ\. |$)", m.group(1), re.S), 1):
            out.append(Unit(f"Annexure D, question {i}", " ".join((qm.group(1) + " " + qm.group(2)).split())))
    return out


def parse_paragraphs(pages: list[str]) -> list[Unit]:
    """Circulars and memos: numbered paragraphs 1., 2., ..."""
    return split_numbered(pages, r"^(\d{1,2})\.\s", "paragraph")


def parse_r_clauses(pages: list[str], letter: str) -> list[Unit]:
    return split_numbered(pages, rf"^({letter}\d{{1,2}})\s", "clause")


def parse_pages(pages: list[str]) -> list[Unit]:
    return [Unit(f"page {i}", clean(t), i) for i, t in enumerate(pages, 1) if clean(t)]


# ---- DOCX (issued text only: insertions dropped, deletions kept) --------------------------------------------------

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def docx_paragraphs(path: Path) -> tuple[list[str], int, int]:
    """Read paragraphs in document order as the document stands WITHOUT its tracked changes (Manual 2.4):
    text inside w:ins is a proposal and is dropped; text inside w:del (w:delText) is still the issued wording."""
    root = ET.fromstring(zipfile.ZipFile(path).read("word/document.xml"))
    body = root.find(W + "body")
    paras, n_ins, n_del = [], 0, 0

    def walk(node, in_ins=False):
        nonlocal n_ins, n_del
        out = []
        for ch in node:
            tag = ch.tag.replace(W, "")
            if tag == "ins":
                n_ins += 1
                walk(ch, True)        # counted, not kept
                continue
            if tag == "del":
                n_del += 1
            if tag in ("t", "delText") and not in_ins:
                out.append(ch.text or "")
            elif tag == "tab" and not in_ins:
                out.append(" ")
            else:
                out.extend(walk(ch, in_ins))
        return out

    for el in body:
        tag = el.tag.replace(W, "")
        if tag == "p":
            line = "".join(walk(el)).strip()
            if line:
                paras.append(line)
        elif tag == "tbl":
            for tr in el.iter(W + "tr"):
                cells = ["".join(walk(tc)).strip() for tc in tr.iter(W + "tc")]
                paras.append(" | ".join(cells))
    return paras, n_ins, n_del


def parse_docx(path: Path) -> tuple[list[Unit], dict]:
    paras, n_ins, n_del = docx_paragraphs(path)
    units: list[Unit] = []
    cur: Unit | None = None
    title = []
    for p in paras:
        m = re.match(r"^(\d{1,2})\.\s+(.+)$", p)
        if m and len(p) < 80:
            if cur:
                units.append(cur)
            cur = Unit(f"section {m.group(1)}", f"{m.group(2)}.", None, m.group(2))
        elif cur:
            cur.text += " " + p
        else:
            title.append(p)
    if cur:
        units.append(cur)
    if title:
        units.insert(0, Unit("title", clean(" ".join(title))))
    return units, {"tracked_insertions": n_ins, "tracked_deletions": n_del, "title": " ".join(title)[:300]}


# ---- Markdown and CSV ---------------------------------------------------------------------------------------------

def parse_faq(text: str) -> list[Unit]:
    units = []
    for i, m in enumerate(re.finditer(r"\*\*(.+?)\*\*\s*\n(.+?)(?=\n\s*\*\*|\Z)", text, re.S), 1):
        units.append(Unit(f"question {i}", f"{m.group(1).strip()} {' '.join(m.group(2).split())}"))
    return units


def parse_bulletin(text: str) -> list[Unit]:
    units = []
    for i, m in enumerate(re.finditer(r"^\s*[-*]\s+(.+)$", text, re.M), 1):
        units.append(Unit(f"item {i}", m.group(1).strip()))
    if not units:
        units.append(Unit("page 1", clean(text)))
    return units


def parse_transcripts(text: str) -> list[Unit]:
    units = []
    for m in re.finditer(r"^## (Call \d+)[^\n]*\n(.*?)(?=^## |\Z)", text, re.S | re.M):
        heading = text[m.start():text.index("\n", m.start())].lstrip("# ").strip()
        units.append(Unit(m.group(1), heading + ". " + " ".join(m.group(2).split())))
    return units


def parse_markdown(text: str) -> list[Unit]:
    units = []
    for i, para in enumerate((p for p in re.split(r"\n\s*\n", text) if p.strip()), 1):
        units.append(Unit(f"paragraph {i}", " ".join(para.split())))
    return units


def read_text(path: Path) -> str:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def parse_csv(path: Path) -> tuple[list[dict], str, str]:
    text = read_text(path)
    try:
        dialect = csv.Sniffer().sniff(text[:2000], delimiters=",;\t|")
        delim = dialect.delimiter
    except csv.Error:
        delim = ","
    rows = list(csv.DictReader(io.StringIO(text), delimiter=delim))
    enc = "utf-8"
    try:
        path.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        enc = "cp1252"
    return rows, delim, enc

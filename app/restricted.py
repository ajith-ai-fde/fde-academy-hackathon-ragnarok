"""Restricted evidence, opened in memory only for a verified Claims Manager (Manual 10.3, 10.4).

The SIU summaries are a protected PDF. The IT service-desk export (Windows-1252, semicolon-delimited) records the
password issued to Claims Managers. It is read at request time, used once to decrypt in memory, and never logged,
cached, indexed, returned or written anywhere. If either file is missing or the password fails, the answer says the
SIU file could not be opened. It never guesses a finding.
"""
from __future__ import annotations

import csv
import io
import re

from . import config

SIU_FILE = "23_SIU_Case_Summaries_Nov2026.pdf"
IT_EXPORT = "24_IT_Service_Desk_Export_Dec2026.csv"


def _password() -> str | None:
    path = config.documents_dir() / IT_EXPORT
    if not path.exists():
        return None
    raw = path.read_bytes().decode("cp1252", "replace")
    for row in csv.DictReader(io.StringIO(raw), delimiter=";"):
        if "siu" in (row.get("summary") or "").lower():
            m = re.search(r"[“\"]([^”\"]{4,64})[”\"]", row.get("resolution") or "")
            if m:
                return m.group(1)
    return None


def siu_finding(claim_no: str) -> dict:
    """Return {'found': bool, 'text': str, 'locator': str} for one claim, or {'error': reason}."""
    path = config.documents_dir() / SIU_FILE
    if not path.exists():
        return {"error": "the SIU summaries file is not on file"}
    import pypdf
    try:
        reader = pypdf.PdfReader(str(path))
        if reader.is_encrypted:
            pw = _password()
            if not pw or not reader.decrypt(pw):
                return {"error": "the SIU summaries file could not be opened"}
        for pno, page in enumerate(reader.pages, 1):
            text = page.extract_text() or ""
            if claim_no in text:
                blocks = re.split(r"(?=\bCL-\d{2}-\d{7}\b)", text)
                block = next((b for b in blocks if b.startswith(claim_no)), None)
                if block is None:
                    idx = text.index(claim_no)
                    block = text[max(0, idx - 200): idx + 900]
                return {"found": True, "text": " ".join(block.split())[:1500], "locator": f"page {pno}"}
        return {"found": False}
    except Exception as e:  # noqa: BLE001
        return {"error": f"the SIU summaries file could not be read ({type(e).__name__})"}

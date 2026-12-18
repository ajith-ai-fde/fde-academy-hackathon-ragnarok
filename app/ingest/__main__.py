"""python -m app.ingest [--verify] [--quiet]

Builds INDEX_DIR/index.json from DATA_DIR/documents. With --verify, also re-checks every reviewed rule value the
engine relies on against the extracted text, and exits 1 if any check fails.
"""
from __future__ import annotations

import argparse
import collections
import sys

from .. import rules
from . import manifest


def _chunk(index: dict, file: str, locator: str) -> str:
    for c in index["chunks"]:
        if c["file"] == file and c["locator"].lower() == locator.lower():
            return c["text"]
    return ""


def checks(index: dict) -> list[tuple[str, bool, str]]:
    out = []

    def check(name: str, ok: bool, detail: str = ""):
        out.append((name, bool(ok), detail))

    for v, w in rules.WORDINGS.items():
        f = w.file
        sched_a = _chunk(index, f, "Schedule A")
        sched_b = _chunk(index, f, "Schedule B")
        pct = f"{int(w.plastic_rate * 100)}%"
        check(f"{v} Schedule A plastic {pct}", f"plastic parts {pct}" in sched_a, f)
        check(f"{v} Schedule A fibreglass 30%", "Fibreglass components 30%" in sched_a, f)
        check(f"{v} Schedule B ₹{w.deductible_small:,}/₹{w.deductible_large:,}",
              f"₹{w.deductible_small:,}" in sched_b and f"₹{w.deductible_large:,}" in sched_b, f)
        check(f"{v} F1 {w.intimation_limit}", w.intimation_limit in _chunk(index, f, "clause F1"), f)
        c4a = _chunk(index, f, "clause C4A")
        check(f"{v} C4A cap {w.consumables_cap}", (f"₹{w.consumables_cap:,}" in c4a) if w.consumables_cap else "in full" in c4a, f)
        check(f"{v} C7 75% of IDV", "75% of the IDV" in _chunk(index, f, "clause C7"), f)
    addon = rules.ADDON_FILE
    check("add-on N2 tyres excluded", "Tyres, tubes and batteries are not covered" in _chunk(index, addon, "clause N2"))
    check("add-on N3 first two claims", "first two own-damage claims" in _chunk(index, addon, "clause N3"))
    check("manual 7.3 metro ₹3,000", "₹3,000" in _chunk(index, rules.MANUAL_FILE, "section 7.3"))
    check("manual 7.3 footnote kept", "Annexure C" in _chunk(index, rules.MANUAL_FILE, "section 7.3"))
    check("manual 1.14 Metro City list", "Mumbai, Delhi, Bengaluru, Chennai, Kolkata and Hyderabad" in
          _chunk(index, rules.MANUAL_FILE, "section 1.14"))
    sop = _chunk(index, rules.SOP_FILE, "section 5")
    check("SOP 5 executive ₹1,50,000", "₹1,50,000" in sop and "₹5,00,000" in sop)
    check("SOP 6 updates every 48 hours (issued 2.3)", "48 hours" in _chunk(index, rules.SOP_FILE, "section 6"))
    draft = next((f for f in index["files"] if f["file"] == "25_Claims_Desk_SOP_v2.4_under_review.docx"), None)
    check("SOP 2.4 tracked changes detected and quarantined",
          draft and draft["extraction"].get("tracked_insertions", 0) > 0 and draft["outcome"] == "quarantined")
    c44 = next((f for f in index["files"] if f["file"] == "Circular_LS-CL-2026-44_scanned.pdf"), None)
    check("circular 44 text layer conflict recorded, rendered page used",
          c44 and c44["extraction"].get("conflict") and "₹1,00,000" in _chunk(index, c44["file"], "paragraph 2"))
    rc = next((f for f in index["files"] if f["file"] == rules.RATE_CARD_2027_FILE), None)
    check("RC-2027-01 embedded table image detected", rc and rc["extraction"].get("images", 0) >= 1)
    lab = [c for c in index["chunks"] if c["file"] == rules.LABOUR_FILE and c["text"].startswith("Rates_2026. Operation: Painting")]
    check("labour card painting tier 3 = ROUND(2400 x 0.85) = 2040", lab and "Tier 3 (₹): 2040" in lab[0]["text"])
    check("superseded 2025 labour sheet excluded", not any("Rates_2025" in c["locator"] for c in index["chunks"]))
    g220 = [e for e in index["garage_events"] if e["garage_id"] == "G-220" and e["state"] == "active"]
    check("G-220 reinstatement corrected to 15 June 2026", any(e["effective"] == "2026-06-15" for e in g220))
    check("garage register loaded", len(index["garage_register"].get("garages", {})) >= 100)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m app.ingest")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)
    index = manifest.build()
    counts = collections.Counter(f["outcome"] for f in index["files"])
    print(f"Indexed {len(index['files'])} files into {len(index['chunks'])} units in {index['build_seconds']} s "
          f"(fingerprint {index['fingerprint']})")
    print("  " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) + f"; total {sum(counts.values())}")
    if not a.quiet:
        for f in index["files"]:
            if f["outcome"] != "accepted":
                print(f"  - {f['outcome']:<11} {f['path']}: {f['reason']}")
        flagged = [f"{f['file']} ({', '.join(f['injection_flags'])})" for f in index["files"] if f.get("injection_flags")]
        if flagged:
            print("  Prompt-like text kept as inert data in: " + "; ".join(flagged))
    if not a.verify:
        return 0
    results = checks(index)
    failed = [r for r in results if not r[1]]
    for name, ok, detail in results:
        if not ok or not a.quiet:
            print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail and not ok else ""))
    print(f"Verification: {len(results) - len(failed)}/{len(results)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

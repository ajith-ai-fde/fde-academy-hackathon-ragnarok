"""Measure retrieval separately from answers.

    python -m eval.retrieve --variants bm25,hybrid,linked --questions eval/retrieval.jsonl

bm25    plain BM25 over every extracted unit, no synonyms, no filters, no rerank
hybrid  + synonym/Hinglish expansion, eligibility and status filters, version/locator/authority rerank
linked  + cross-reference following from the top 5 (7.3 -> 1.14 -> Annexure C, circular chains)

A question is a hit@k when its labelled file+locator is among the first k results (for `linked`, among the
first k results or the supporting chain they pull in). Labels are only used here to score, never to search.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import retrieval  # noqa: E402

VARIANTS = {
    "bm25": dict(synonyms=False, filters=False, rerank=False, links=False),
    "hybrid": dict(synonyms=True, filters=True, rerank=True, links=False),
    "linked": dict(synonyms=True, filters=True, rerank=True, links=True),
}


def matches(chunk: dict, file: str, locator: str) -> bool:
    if chunk["file"] != file:
        return False
    loc, want = chunk["locator"].lower(), locator.lower()
    m = re.fullmatch(r"([\w ]+)!([a-z]+)(\d+)", want)
    if m:                                  # spreadsheet cell: match its sheet and row
        return f"sheet {m.group(1)}, row {m.group(3)}" in loc
    if re.search(rf"(^|[\s,]){re.escape(want)}($|[\s,])", loc) or loc.endswith(want):
        return True
    return want in chunk["text"].lower() and len(want) >= 4 and not re.fullmatch(r"[\d.]+", want)


def run(questions: list[dict], variant: str, k: int = 5) -> list[dict]:
    opts = VARIANTS[variant]
    rows = []
    for q in questions:
        t0 = time.perf_counter()
        hits = retrieval.search(q["question"], role=q["user"]["role"], k=k, **opts)
        ms = (time.perf_counter() - t0) * 1000
        ranked = [h for h in hits if h.via == "search"]
        chain = [h for h in hits if h.via == "link"]
        rank = next((h.rank for h in ranked if matches(h.chunk, q["file"], q["locator"])), None)
        in_chain = any(matches(h.chunk, q["file"], q["locator"]) for h in chain)
        rows.append({"id": q["id"], "kind": q["kind"], "rank": rank, "in_chain": in_chain,
                     "hit1": rank == 1, "hit5": (rank is not None and rank <= k) or (variant == "linked" and in_chain),
                     "top": [h.citation for h in ranked[:3]], "ms": round(ms, 1)})
    return rows


def summarise(rows: list[dict]) -> dict:
    by = collections.defaultdict(list)
    for r in rows:
        by[r["kind"]].append(r)
    pct = lambda xs, key: round(100 * sum(1 for x in xs if x[key]) / len(xs), 1) if xs else 0.0
    return {"n": len(rows), "hit@1": pct(rows, "hit1"), "hit@5": pct(rows, "hit5"),
            "by_kind": {k: {"n": len(v), "hit@1": pct(v, "hit1"), "hit@5": pct(v, "hit5")} for k, v in sorted(by.items())},
            "median_ms": sorted(r["ms"] for r in rows)[len(rows) // 2] if rows else 0}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", default="bm25,hybrid,linked")
    ap.add_argument("--questions", default="eval/retrieval.jsonl")
    ap.add_argument("--out", default=".build/retrieval_results.json")
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()
    qs = [json.loads(l) for l in open(a.questions, encoding="utf-8") if l.strip()]
    retrieval.load()
    report = {}
    for v in a.variants.split(","):
        rows = run(qs, v, a.k)
        report[v] = {"summary": summarise(rows), "rows": rows}
        s = report[v]["summary"]
        kinds = "  ".join(f"{k} {d['hit@5']:.0f}%({d['n']})" for k, d in s["by_kind"].items())
        print(f"{v:<7} hit@1 {s['hit@1']:5.1f}%  hit@5 {s['hit@5']:5.1f}%  median {s['median_ms']} ms   | {kinds}")
        if a.verbose:
            for r in rows:
                if not r["hit5"]:
                    print(f"   miss {r['id']} ({r['kind']}): top {r['top']}")
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(report, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

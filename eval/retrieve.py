"""Measure retrieval separately from answers.

    python -m eval.retrieve --variants bm25,hybrid,linked --questions eval/retrieval.jsonl

bm25    plain BM25 over every extracted unit, no synonyms, no filters, no rerank
hybrid  + synonym/Hinglish expansion, eligibility and status filters, version/locator/authority rerank
linked  + cross-reference following from the top 5 (7.3 -> 1.14 -> Annexure C, circular chains)

hit@k counts only ranked results. Expanded coverage includes the separately traversed links.
--answers checks the local engine's emitted sources against labels, independently of search rank.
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
        return f"sheet {m.group(1)}, row {m.group(3)}" == loc
    if re.search(rf"(^|[\s,]){re.escape(want)}($|[\s,])", loc):
        return True
    return False


def run(questions: list[dict], variant: str, k: int = 5) -> list[dict]:
    if k < 1:
        raise ValueError("k must be positive")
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
                     "hit1": rank == 1, "ranked_hit": rank is not None,
                     "expanded_hit": rank is not None or in_chain, "extra_units": len(chain),
                     "top": [h.citation for h in ranked[:3]], "ms": round(ms, 1)})
    return rows


def summarise(rows: list[dict], k: int = 5) -> dict:
    by = collections.defaultdict(list)
    for r in rows:
        by[r["kind"]].append(r)
    pct = lambda xs, key: round(100 * sum(1 for x in xs if x[key]) / len(xs), 1) if xs else 0.0
    return {"n": len(rows), "hit@1": pct(rows, "hit1"), f"hit@{k}": pct(rows, "ranked_hit"),
            "expanded": pct(rows, "expanded_hit"),
            "by_kind": {kind: {"n": len(v), "hit@1": pct(v, "hit1"), f"hit@{k}": pct(v, "ranked_hit")} for kind, v in sorted(by.items())},
            "median_ms": sorted(r["ms"] for r in rows)[len(rows) // 2] if rows else 0}


def answer_coverage(questions: list[dict]) -> dict:
    """Measure returned citations only. A matching source cannot establish answer correctness."""
    from app.answer import answer
    ix = retrieval.load()
    misses, incomplete = [], []
    for q in questions:
        user = q["user"]
        result = answer(q["question"], user["id"], user["role"])
        cited = [ix.chunk(*src.split(", ", 1)) for src in result.sources if ", " in src]
        found = [any(c and matches(c, label["file"], label["locator"]) for c in cited)
                 for label in [q, *q.get("also", [])]]
        if not found[0]:
            misses.append(q["id"])
        if not all(found):
            incomplete.append(q["id"])
    return {"n": len(questions), "primary": len(questions) - len(misses), "missing_primary": misses,
            "all_required": len(questions) - len(incomplete), "incomplete": incomplete}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", default="bm25,hybrid,linked")
    ap.add_argument("--questions", default="eval/retrieval.jsonl")
    ap.add_argument("--out", default=".build/retrieval_results.json")
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--answers", action="store_true")
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()
    qs = [json.loads(l) for l in open(a.questions, encoding="utf-8") if l.strip()]
    ix = retrieval.load()
    report = {"fingerprint": ix.fingerprint}
    metric = f"hit@{a.k}"
    for v in a.variants.split(","):
        rows = run(qs, v, a.k)
        report[v] = {"summary": summarise(rows, a.k), "rows": rows}
        s = report[v]["summary"]
        kinds = "  ".join(f"{k} {d[metric]:.0f}%({d['n']})" for k, d in s["by_kind"].items())
        print(f"{v:<7} hit@1 {s['hit@1']:5.1f}%  {metric} {s[metric]:5.1f}%  expanded {s['expanded']:5.1f}%  median {s['median_ms']} ms   | {kinds}")
        if a.verbose:
            for r in rows:
                if not r["ranked_hit"]:
                    print(f"   miss {r['id']} ({r['kind']}, link={r['in_chain']}): top {r['top']}")
    if a.answers:
        report["local_answers"] = answer_coverage(qs)
        print("Local citation coverage", report["local_answers"])
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(report, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

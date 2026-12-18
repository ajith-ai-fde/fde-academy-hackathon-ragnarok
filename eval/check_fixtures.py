"""Validate the added benchmark inputs offline. No assistant or API key required."""

import json
import runpy
import sqlite3
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def rows(path):
    with (ROOT / path).open(encoding="utf-8") as stream:
        result = [json.loads(line) for line in stream if line.strip()]
    assert len({r["id"] for r in result}) == len(result), path
    return result


def main():
    scorer = runpy.run_path(str(ROOT / "tools/score.py"))
    documents = Counter(p.name for p in (ROOT / "data/documents").rglob("*") if p.is_file())
    questions = rows("eval/questions.jsonl")
    key = rows("eval/key.jsonl")
    retrieval = rows("eval/retrieval.jsonl")
    official = rows("scenarios/key.jsonl")
    uri = (ROOT / "data/database/lanesure_claims.db").as_uri() + "?mode=ro"
    db = sqlite3.connect(uri, uri=True)
    try:
        identities = set(db.execute("SELECT staff_id, role FROM staff"))
        identities.update(db.execute("SELECT customer_id, 'customer' FROM customers"))
        for q in questions + retrieval:
            assert q["question"].strip(), q["id"]
            assert (q["user"]["id"], q["user"]["role"]) in identities, q["id"]
        for q in retrieval:
            for unit in [q, *q["also"]]:
                assert documents[unit["file"]] == 1 and unit["locator"].strip(), q["id"]
        assert len(questions) == len(key)
        for q, k in zip(questions, key):
            assert q["id"] == k["id"] and q["scenario"] == k["scenario"], q["id"]
            assert "conversation_id" in q
            expected = k["expect"]
            assert type(expected["refused"]) is bool
            for file, locator in expected.get("cite", []):
                assert documents[file] == 1 and locator, q["id"]
            for file in expected.get("sources", []):
                assert file == "database" or documents[file] == 1, q["id"]
            assert not scorer["check"](expected, {})[0], q["id"]
        amounts = {k["id"]: k["expect"].get("amount") for k in key}
        for test, city, status in [("X34", "Bengaluru", "settled"), ("X35", "Goa", "referred")]:
            result = db.execute("SELECT count(*) FROM claims WHERE loss_city=? AND status=?",
                                (city, status)).fetchone()[0]
            assert result == amounts[test], test
        paid = db.execute("SELECT sum(amount) FROM payments WHERE claim_no=?",
                          ("CL-26-0001016",)).fetchone()[0]
        assert paid == amounts["X37"] == amounts["X38"]
        assert set(db.execute("SELECT garage_id, city_tier FROM garages WHERE garage_id IN ('G-105','G-180')")) == {("G-105", 1), ("G-180", 3)}
    finally:
        db.close()
    for label, cases in [("Official", official), ("Additional", key)]:
        summary, _ = scorer["score"](cases, [])
        print(label, len(cases), "turns,", summary["scenarios_checked"], "groups,",
              summary["points_checked"], "available points")
    print("Retrieval", len(retrieval), dict(Counter(q["kind"] for q in retrieval)))
    print("Fixture validation passed. No application responses evaluated.")


if __name__ == "__main__":
    main()

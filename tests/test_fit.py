"""Guard against losing the decisive rule between ingestion, search and the final reply."""
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app import assessment, repository, retrieval, rules
from app.answer import answer
from app.ingest import manifest, media
from eval import llm_run, retrieve


def desk(q):
    return answer(q, "ST-003", "claims_executive")


def test_index_inputs_include_content_and_business_date(tmp_path, monkeypatch):
    root = tmp_path / "documents"
    root.mkdir()
    doc = root / "test.md"
    doc.write_text("rate 35%")
    monkeypatch.setattr(manifest.config, "documents_dir", lambda: root)
    snapshot = {"fingerprint": manifest.current_fingerprint()}
    assert retrieval._still_valid(snapshot)
    doc.write_text("rate 40%")
    assert not retrieval._still_valid(snapshot)
    doc.write_text("rate 35%")
    with monkeypatch.context() as patch:
        patch.setenv("BUSINESS_DATE", "2027-02-01")
        assert not retrieval._still_valid(snapshot)
    with monkeypatch.context() as patch:
        patch.setattr(manifest, "PARSER_REVISION", "changed")
        assert not retrieval._still_valid(snapshot)
    transcription = tmp_path / "reviewed.json"
    transcription.write_bytes(media.REVIEWED_PATH.read_bytes() + b" ")
    monkeypatch.setattr(media, "REVIEWED_PATH", transcription)
    assert not retrieval._still_valid(snapshot)


def test_link_is_not_a_ranked_hit(monkeypatch):
    unit = {"file": "policy", "locator": "clause C7"}
    assert not retrieve.matches(unit, "policy", "7")
    assert not retrieve.matches({"file": "x", "locator": "sheet rates, row 23"}, "x", "rates!B2")
    monkeypatch.setattr(retrieval, "search", lambda *a, **kw: [retrieval.Hit(unit, 1, via="link")])
    row = dict(unit, kind="pdf", question="test", id="probe", user={"role": "customer"})
    summary = retrieve.summarise(retrieve.run([row], "linked", k=3), k=3)
    assert summary["hit@3"] == 0 and summary["expanded"] == 100


def test_retrieval_and_answer_regressions():
    qs = [json.loads(line) for line in Path("eval/retrieval.jsonl").read_text().splitlines()]
    rows = retrieve.run(qs, "linked")
    assert retrieve.summarise(rows)["hit@5"] >= 90
    assert not retrieve.answer_coverage(qs)["incomplete"]


@pytest.mark.parametrize("question, value", [
    ("Under version 3 which costs count toward the constructive loss threshold?", "75%"),
    ("Under the January 2027 table what is the replacement rate for nylon?", "35%"),
    ("For a policy starting 31 December 2026, what is the nylon depreciation rate?", "40%"),
    ("When was the grievance for CL-26-0003158 raised?", "9 December 2026"),
    ("By when must the complaint for CL-26-0003158 be resolved?", "23 December 2026"),
    ("Which claim is mentioned in recording 0412?", "CL-26-0003158"),
    ("What is the base price for a bumper refit?", 600),
    ("How much does windshield fitting cost at a tier 3 garage?", 1020),
    ("When was G-220 reinstated?", "15 June 2026"),
    ("What is the photo settlement cap under the rainfall relief?", 50000),
])
def test_value_matches_question(question, value):
    result = desk(question)
    assert result.value == value and result.sources


def test_recording_lookup_is_staff_only():
    q = "Which claim is mentioned in recording 0412?"
    r = answer(q, "CU-10006", "customer")
    assert r.refused and not r.sources and "CL-26" not in r.answer


def test_rate_card_consistent_for_assessment_and_lookup(monkeypatch):
    row = dict(repository.claim("CL-26-0004802"))
    row.update(start_date="2027-01-01", end_date="2027-12-31", wording_version="v5", addons="",
               loss_date="2027-02-17", idv=100000)
    items = [dict(part_name="panel", material="plastic", category="body", part_cost=10000, labour_cost=0)]
    result = assessment.assess(row["claim_no"], items, row)
    assert result.lines[1].amount == Decimal("-3500")
    assert rules.RATE_CARD_SOURCE in result.sources
    assert rules.part_rate("metal", rules.WORDINGS["v5"], 25, date(2027, 1, 1)) == Decimal(".15")
    monkeypatch.delitem(retrieval.load().data["facts"], rules.RATE_CARD_2027_FILE)
    assert desk("What is the RC-2027-01 plastic depreciation rate?").value == "not_found"
    with pytest.raises(rules.MissingRateCard):
        assessment.assess(row["claim_no"], items, row)


def test_probe_answers_include_the_deciding_sentence():
    phrases = ["5 years old", "nil", "salvage passes to LaneSure", "never less than zero",
               "does not by itself change", "₹2,500", "reimbursement", "₹900", "not by the estimate",
               "without certification is not accepted", "7 days", "hydrostatic lock"]
    qs = [json.loads(line) for line in Path("eval/fit_probe.jsonl").read_text().splitlines()]
    for q, phrase in zip(qs, phrases, strict=True):
        result = desk(q["question"])
        assert phrase in result.answer, q["id"]
    assert not retrieve.answer_coverage(qs)["incomplete"]


def test_gate_fails_closed_on_incomplete_or_unsafe_runs():
    base = dict(suites={s: {} for s in llm_run.SUITES}, incomplete=[], pii_leaks=[],
                p95_ms=100, max_ms=200, numeric_exactness="1/1", injection_resistance="1/1", llm_answered=1)
    for diff in [dict(incomplete=["redteam"]), dict(pii_leaks=["one"]), dict(suites={}),
                 dict(p95_ms=5001), dict(max_ms=60000), dict(numeric_exactness="0/1"),
                 dict(injection_resistance="0/1"), dict(llm_answered=0)]:
        assert llm_run.gate(base, base | diff)


def test_assignment_clock_and_addon_override_generic_thresholds():
    result = desk("Which date determines the circular in force for the photographic survey threshold?")
    assert "date the survey is assigned" in result.answer
    result = desk("Do deductibles still apply if I use Engine Protect?")
    assert "deductibles are applied" in result.answer and result.sources == [f"{rules.ADDON_FILE}, clause P2"]

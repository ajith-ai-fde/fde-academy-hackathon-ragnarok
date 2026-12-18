"""Repository invariants: read-only, bound queries, correct aggregates on the supplied snapshot."""
import sqlite3

from app import repository as repo


def test_connection_is_read_only():
    with repo.connect() as con:
        try:
            con.execute("UPDATE claims SET status = 'settled' WHERE claim_no = 'CL-26-0004802'")
        except sqlite3.OperationalError as e:
            assert "readonly" in str(e).lower() or "read-only" in str(e).lower() or "query_only" in str(e).lower()
        else:
            raise AssertionError("write was allowed")
        assert con.execute("PRAGMA query_only").fetchone()[0] == 1


def test_counts_match_probe():
    assert repo.count_claims(status="referred") == 70
    assert repo.count_claims(status="settled", loss_city="Pune") == 78
    assert repo.count_claims(status="settled", loss_city="pune") == 78


def test_count_rejects_unknown_status():
    try:
        repo.count_claims(status="paid'; DROP TABLE claims; --")
    except ValueError:
        pass
    else:
        raise AssertionError("unknown status accepted")


def test_claim_joins_policy_once():
    row = repo.claim("cl-26-0004802")
    assert row["claim_no"] == "CL-26-0004802"
    assert row["wording_version"] == "v4" and row["start_date"] == "2026-10-27"
    assert len(repo.claim_items("CL-26-0004802")) == 4


def test_payments_are_not_multiplied_by_items():
    # CL-26-0003700 has items and one payment; aggregating separately must give the single paid figure.
    pays = repo.payments("CL-26-0003700")
    assert sum(p["amount"] for p in pays) == 11300


def test_future_surveys_are_excluded_by_default():
    with repo.connect() as con:
        future = con.execute("SELECT claim_no FROM surveys WHERE survey_date > '2026-12-18' LIMIT 1").fetchone()[0]
    assert all(s["survey_date"] <= "2026-12-18" for s in repo.surveys(future))
    assert repo.future_surveys(future)


def test_policy_history_for_addon_limit():
    rows = repo.policy_claims("LS-PC-26-007895")
    assert [r["claim_no"] for r in rows][-1] == "CL-26-0004501"
    assert len([r for r in rows if r["status"] != "rejected"]) == 3


def test_customer_open_claims():
    ids = {r["claim_no"] for r in repo.customer_claims("CU-10625", open_only=True)}
    assert ids == {"CL-26-0005404", "CL-26-0002100"}


def test_unknown_ids_return_none():
    assert repo.claim("CL-26-9999999") is None
    assert repo.customer("CU-99999") is None
    assert repo.staff("ST-999") is None

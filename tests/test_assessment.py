"""Hand-worked payable amounts and rule boundaries. Figures were recomputed by hand from the wordings."""
from datetime import date
from decimal import Decimal

from app import assessment, rules
from app import repository as repo


def _pay(claim_no):
    return assessment.assess(claim_no)


def test_standard_v4_regression_35970():
    a = _pay("CL-26-0004802")
    assert (a.version, a.basis, a.payable, a.age_months) == ("v4", "repair", 35970, 24)
    assert any("01_Policy_Wording_Private_Car_v4.pdf, clause C8" == s for s in a.sources)
    assert a.excluded and a.excluded[0].amount == Decimal(1800)


def test_independent_recompute_25070():
    assert _pay("CL-26-0001016").payable == 25070


def test_nil_dep_first_claim_12800():
    a = _pay("CL-26-0001231")
    assert a.zd_applied and a.payable == 12800


def test_total_loss_v3_274000():
    a = _pay("CL-26-0002389")
    assert a.basis == "total_loss" and a.payable == 274000
    assert any("clause C7" in s for s in a.sources)


def test_third_claim_loses_nil_dep_31210():
    a = _pay("CL-26-0004501")
    assert not a.zd_applied and a.payable == 31210


def test_v3_older_policy_31590():
    assert _pay("CL-26-0002263").payable == 31590


def test_follow_up_estimate_19940():
    assert _pay("CL-26-0001847").payable == 19940


def test_flood_engine_with_engine_protect_109200():
    a = _pay("CL-26-0003895")
    assert a.version == "v3" and a.payable == 109200 and a.age_months == 146


def test_completed_months_boundaries():
    assert rules.completed_months(date(2024, 11, 26), date(2026, 12, 17)) == 24
    assert rules.completed_months(date(2024, 11, 26), date(2026, 12, 26)) == 25
    assert rules.completed_months(date(2026, 1, 31), date(2026, 2, 28)) == 0


def test_metal_band_edges():
    w = rules.WORDINGS["v4"]
    assert rules.part_rate("metal", w, 6) == Decimal("0")
    assert rules.part_rate("metal", w, 7) == Decimal("0.05")
    assert rules.part_rate("metal", w, 120) == Decimal("0.40")
    assert rules.part_rate("metal", w, 121) == Decimal("0.50")


def test_wording_selection_by_start_date():
    assert rules.wording_for_start(date(2026, 9, 30)) == "v3"
    assert rules.wording_for_start(date(2026, 10, 1)) == "v4"
    assert rules.wording_for_start(date(2026, 12, 14)) == "v4"
    assert rules.wording_for_start(date(2026, 12, 15)) == "v5"


def test_total_loss_equality_stays_repair():
    row = dict(repo.claim("CL-26-0004802"))
    row["idv"] = 60400   # 75% of 60,400 = 45,300 = gross: equality is not "exceeds", so repair basis
    a = assessment.assess(row["claim_no"], claim_row=row)
    assert a.basis == "repair"
    row["idv"] = 60399
    assert assessment.assess(row["claim_no"], claim_row=row).basis == "total_loss"


def test_v5_consumables_cap():
    row = dict(repo.claim("CL-26-0004802"))
    row.update(start_date="2026-12-16", end_date="2027-12-15", wording_version="v5", addons="CON",
               loss_date="2026-12-17")
    items = [{"part_name": "Consumables", "material": "consumable", "category": "consumable", "part_cost": 6800,
              "labour_cost": 0}]
    a = assessment.assess(row["claim_no"], items=items, claim_row=row)
    allowed = [l for l in a.lines if l.label == "Consumables allowed"][0].amount
    assert allowed == Decimal(5000)


def test_payable_never_negative():
    row = dict(repo.claim("CL-26-0004802"))
    items = [{"part_name": "Clip", "material": "plastic", "category": "body", "part_cost": 100, "labour_cost": 0}]
    assert assessment.assess(row["claim_no"], items=items, claim_row=row).payable == 0


def test_indian_grouping():
    assert assessment.inr(274000) == "₹2,74,000"
    assert assessment.inr(109200) == "₹1,09,200"
    assert assessment.inr(35970) == "₹35,970"
    assert assessment.inr(950) == "₹950"

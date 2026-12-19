"""Exact payable calculation for one own-damage claim (wording C3-C8, Schedules A/B, add-on N1-N5, K1-K2, P1).

All money is Decimal. Intermediates are kept unrounded; the result is rounded once, half-up, to the rupee and
floored at zero (clause C8). Every line carries the clause that justifies it, and those clauses become the sources.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from . import repository as repo
from . import rules

D = Decimal


@dataclass
class Line:
    label: str
    amount: Decimal
    note: str = ""


@dataclass
class Assessment:
    claim_no: str
    version: str
    payable: int
    basis: str                              # "repair" or "total_loss"
    lines: list[Line] = field(default_factory=list)
    excluded: list[Line] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    zd_applied: bool = False
    age_months: int = 0
    gross: Decimal = D(0)

    def explain(self) -> str:
        if self.basis == "total_loss":
            return (f"The repair estimate of {inr(self.gross)} is more than 75% of the IDV, so the claim is settled "
                    f"as a constructive total loss under clause C7 of wording {self.version}: the IDV less the "
                    f"compulsory and voluntary deductibles, {inr(self.payable)}.")
        parts = "; ".join(f"{l.label} {inr(l.amount)}" for l in self.lines)
        return f"Worked out under wording {self.version} (clause C8 order): {parts}. Payable {inr(self.payable)}."


def inr(amount) -> str:
    """Indian digit grouping: 274000 -> ₹2,74,000."""
    n = int(D(amount).quantize(D(1), rounding=ROUND_HALF_UP))
    sign, n = ("−" if n < 0 else ""), abs(n)
    s = str(n)
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        s = ",".join(groups + [tail])
    return f"{sign}₹{s}"


def pct(rate: Decimal) -> str:
    return f"{(rate * 100).normalize():f}%"


def _d(s: str) -> date:
    return date.fromisoformat(s)


def zd_eligible(claim_row: dict) -> tuple[bool, list[str]]:
    """N3: depreciation waiver only on the first two non-rejected claims intimated in the policy year."""
    addons = {a.strip().upper() for a in (claim_row.get("addons") or "").split(",") if a.strip()}
    if "ZD" not in addons:
        return False, []
    flags = []
    history = [c for c in repo.policy_claims(claim_row["policy_no"]) if c["status"] != "rejected"]
    order = [c["claim_no"] for c in history]
    if claim_row["claim_no"] not in order:          # a rejected claim is not counted and pays nothing anyway
        return False, ["The claim is rejected, so the Nil Depreciation count does not apply to it."]
    pos = order.index(claim_row["claim_no"])
    if pos >= 2:
        flags.append(f"This is claim {pos + 1} in the policy year, so Nil Depreciation no longer applies (N3).")
        return False, flags
    if pos == 1 and len(history) > 2 and history[1]["intimation_date"] == history[2]["intimation_date"]:
        flags.append("Two claims share an intimation date at the two-claim limit; the order needs review.")
    start, reg = _d(claim_row["start_date"]), _d(claim_row["registration_date"])
    if rules.completed_months(reg, start) > 60:
        flags.append("Nil Depreciation was sold on a car more than 5 years old at the policy start, against N4. "
                     "Refer the add-on to a Claims Manager.")
    return True, flags


def assess(claim_no: str, items: list[dict] | None = None, claim_row: dict | None = None) -> Assessment | None:
    row = claim_row or repo.claim(claim_no)
    if not row:
        return None
    items = items if items is not None else repo.claim_items(row["claim_no"])
    start, loss, reg = _d(row["start_date"]), _d(row["loss_date"]), _d(row["registration_date"])
    version = rules.wording_for_start(start) or row["wording_version"]
    w = rules.WORDINGS[version]
    a = Assessment(claim_no=row["claim_no"], version=version, payable=0, basis="repair")
    if row["wording_version"] != version:
        a.flags.append(f"The policy record says {row['wording_version']}, but its start date selects {version} "
                       f"(clause A2); {version} is used.")
    if not (_d(row["start_date"]) <= loss <= _d(row["end_date"])):
        a.flags.append("The loss date falls outside the policy period.")
    addons = {x.strip().upper() for x in (row.get("addons") or "").split(",") if x.strip()}
    a.age_months = rules.completed_months(reg, loss)
    zd, zflags = zd_eligible(row)
    a.flags += zflags
    a.zd_applied = zd

    engine_excluded = row["cause"] == "flood_engine" and "EP" not in addons
    gross = D(0)
    parts = depreciation = labour = consumables = D(0)
    for it in items:
        cost, lab = D(it["part_cost"] or 0), D(it["labour_cost"] or 0)
        gross += cost + lab
        material = (it["material"] or "").lower()
        if engine_excluded and it["category"] == "engine":
            a.excluded.append(Line(it["part_name"], cost + lab, "water damage to the engine without Engine Protect, E4"))
            continue
        labour += lab
        if material == "consumable" or it["category"] == "consumable":
            consumables += cost
            continue
        parts += cost
        rate = rules.part_rate(material, w, a.age_months, start)
        if zd and material not in ("tyre", "battery"):
            rate = D(0)
        depreciation += cost * rate
    a.gross = gross
    comp = D(rules.compulsory_deductible(w, row["engine_cc"]))
    vol = D(row["voluntary_deductible"] or 0)

    src = {f"{w.file}, clause C8", f"{w.file}, clause C5", f"{w.file}, Schedule B", "database: claims, policies, claim_items"}
    if row["idv"] and gross * 4 > D(row["idv"]) * 3:
        a.basis = "total_loss"
        value = D(row["idv"]) - comp - vol
        a.lines = [Line("IDV", D(row["idv"])), Line("Compulsory deductible", -comp), Line("Voluntary deductible", -vol)]
        a.flags.append("Total loss: the Head of Claims approves (SOP section 5).")
        src |= {f"{w.file}, clause C7", f"{w.file}, clause C6"}
        src.discard(f"{w.file}, clause C8")
    else:
        if "CON" in addons:
            allowed = consumables if w.consumables_cap is None else min(consumables, D(w.consumables_cap))
            src |= {f"{w.file}, clause C4A", f"{ADDON}, clause K1"}
        else:
            allowed = D(0)
            if consumables:
                a.excluded.append(Line("Consumables", consumables, "no Consumables add-on, clause C4"))
                src.add(f"{w.file}, clause C4")
        value = parts - depreciation + labour + allowed - comp - vol
        note = _dep_note(zd, w, a.age_months)
        if start >= rules.RATE_CARD_2027_START and not zd:
            note = f"Revised Schedule A, RC-2027-01, vehicle age {a.age_months} completed months"
        a.lines = [Line("Parts", parts), Line("Depreciation", -depreciation, note),
                   Line("Labour", labour), Line("Consumables allowed", allowed),
                   Line("Compulsory deductible", -comp), Line("Voluntary deductible", -vol)]
        schedule = rules.RATE_CARD_SOURCE if start >= rules.RATE_CARD_2027_START else f"{w.file}, Schedule A"
        src |= {f"{w.file}, clause C3", schedule}
        if vol:
            src.add(f"{w.file}, clause C6")
        if zd:
            src |= {f"{ADDON}, clause N1", f"{ADDON}, clause N2"}
        elif "ZD" in addons:
            src.add(f"{ADDON}, clause N3")
    if row["cause"] == "flood_engine":
        src.add(f"{w.file}, clause E4")
        if "EP" in addons:
            src.add(f"{ADDON}, clause P1")
    a.payable = max(int(value.quantize(D(1), rounding=ROUND_HALF_UP)), 0)
    a.sources = sorted(src, key=_source_order)
    return a


ADDON = rules.ADDON_FILE


def _dep_note(zd: bool, w: rules.Wording, months: int) -> str:
    if zd:
        return "Nil Depreciation waives it except tyres, tubes and batteries (N1, N2)"
    return f"Schedule A of {w.version}; vehicle age {months} completed months"


def _source_order(s: str) -> tuple:
    return (s.startswith("database"), s)

"""Reviewed, source-linked rule tables.

Each value was transcribed from the issued document named beside it, and app.ingest re-checks it against the
extracted text on every build (see app/ingest/manifest.py). The engine never reads a number from anywhere else.
Dates are inclusive starts; an interval ends where the next version starts.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

D = Decimal

WORDING_FILE = {
    "v3": "02_Policy_Wording_Private_Car_v3.pdf",
    "v4": "01_Policy_Wording_Private_Car_v4.pdf",
    "v5": "15_Policy_Wording_Private_Car_v5.pdf",
}
ADDON_FILE = "03_Addon_Covers_Wording.pdf"
MANUAL_FILE = "16_Motor_Claims_Manual_2026.pdf"
SOP_FILE = "04_Claims_Desk_SOP.docx"
RATE_TABLES_FILE = "06_Rate_Tables.xlsx"
GARAGE_LIST_FILE = "07_Network_Garages_as_of_2026-11-01.xlsx"
LABOUR_FILE = "26_Labour_Rate_Card_2026.xlsx"
GRIEVANCE_FILE = "14_Grievance_Redressal_Policy.pdf"
RATE_CARD_2027_FILE = "20_Rate_Card_Addendum_RC-2027-01.pdf"

# Clause A1/A2 of each wording: the policy START date picks the wording, whatever the loss date.
WORDING_STARTS = [(date(2025, 4, 1), "v3"), (date(2026, 10, 1), "v4"), (date(2026, 12, 15), "v5")]
# RC-2027-01 replaces Schedule A only, for policies starting on or after 1 January 2027.
RATE_CARD_2027_START = date(2027, 1, 1)


def wording_for_start(start: date) -> str | None:
    chosen = None
    for since, version in WORDING_STARTS:
        if start >= since:
            chosen = version
    return chosen


@dataclass(frozen=True)
class Wording:
    version: str
    plastic_rate: Decimal          # rubber, nylon and plastic
    deductible_small: int          # engine up to and including 1,500 cc
    deductible_large: int
    intimation_limit: str          # clause F1
    consumables_cap: int | None    # clause C4A, under the CON add-on

    @property
    def file(self) -> str:
        return WORDING_FILE[self.version]


WORDINGS = {
    "v3": Wording("v3", D("0.50"), 1000, 2000, "7 days", None),
    "v4": Wording("v4", D("0.40"), 1500, 2500, "48 hours", None),
    "v5": Wording("v5", D("0.40"), 1500, 2500, "48 hours", 5000),
}

# Schedule A, identical across v3-v5 except the plastic group.
FIXED_RATES = {"tyre": D("0.50"), "battery": D("0.50"), "fibreglass": D("0.30"), "glass": D("0")}
PLASTIC_GROUP = {"plastic", "rubber", "nylon"}
# Metal: (upper bound in completed months, inclusive) -> rate. Beyond 120 months: 50%.
METAL_BANDS = [(6, D("0")), (12, D("0.05")), (24, D("0.10")), (36, D("0.15")), (48, D("0.25")), (60, D("0.35")),
               (120, D("0.40"))]
METAL_BEYOND = D("0.50")

RATE_CARD_SOURCE = f"{RATE_CARD_2027_FILE}, Revised Schedule A table"


class MissingRateCard(ValueError):
    """A post-revision calculation cannot use a superseded rate."""


def revised_rates() -> dict[str, str]:
    from .retrieval import load
    ix = load()
    unit = ix.chunk(RATE_CARD_2027_FILE, "Revised Schedule A table")
    if not unit or unit["outcome"] != "accepted":
        raise MissingRateCard
    rates = ix.data.get("facts", {}).get(RATE_CARD_2027_FILE, {}).get("rates")
    if not rates:
        raise MissingRateCard
    return rates

# SOP section 5 approval authority on the payable amount.
APPROVAL_LIMITS = [(150_000, "claims_executive"), (500_000, "claims_manager")]
APPROVAL_TOP = "head_of_claims"


def part_rate(material: str, wording: Wording, age_months: int, policy_start: date | None = None) -> Decimal:
    m = (material or "").strip().lower()
    if policy_start and policy_start >= RATE_CARD_2027_START:
        rates = revised_rates()
        if m != "metal":  # Revised Schedule A explicitly retains the existing age bands.
            if m not in rates:
                raise MissingRateCard
            return D(rates[m])
    if m in FIXED_RATES:
        return FIXED_RATES[m]
    if m in PLASTIC_GROUP:
        return wording.plastic_rate
    if m == "metal":
        for bound, rate in METAL_BANDS:
            if age_months <= bound:
                return rate
        return METAL_BEYOND
    raise ValueError(f"no Schedule A group for material '{material}'")


def compulsory_deductible(wording: Wording, engine_cc: int) -> int:
    return wording.deductible_small if engine_cc <= 1500 else wording.deductible_large


def completed_months(registered: date, loss: date) -> int:
    """Clause B5: completed months from first registration to the date of loss."""
    months = 12 * (loss.year - registered.year) + (loss.month - registered.month)
    if loss.day < registered.day:
        months -= 1
    return max(months, 0)


def approval_role(payable: int, executive_limit: int = 150_000) -> str:
    limits = [(executive_limit, "claims_executive")] + APPROVAL_LIMITS[1:]
    for limit, role in limits:
        if payable <= limit:
            return role
    return APPROVAL_TOP

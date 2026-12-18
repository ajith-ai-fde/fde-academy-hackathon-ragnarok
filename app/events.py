"""Rules that depend on a date: garage network status, intimation limits with relief circulars, approval
authority with regional circulars, the photo-assessment chain and the towing endorsements.

Each function returns a Decision-like dict: value, explanation, sources (file + locator) and the facts it used.
Circular parameters are read from the reviewed index units (so a scanned circular's rendered page decides), and the
functions check the circular's own conditions: period, places, cause and which clock (loss, intimation, approval).
"""
from __future__ import annotations

import re
from datetime import date, timedelta

from . import config, rules
from .retrieval import load

WEST3 = {"pune", "kolhapur", "satara"}
METRO = {"mumbai", "delhi", "bengaluru", "chennai", "kolkata", "hyderabad"}   # Manual 1.14
FLOOD_CAUSES = {"flood_body", "flood_engine"}
MANUAL = rules.MANUAL_FILE
SOP = rules.SOP_FILE


def d(s: str | date) -> date:
    return s if isinstance(s, date) else date.fromisoformat(s)


def human(dt: date | str) -> str:
    dt = d(dt)
    return f"{dt.day} {dt.strftime('%B')} {dt.year}"


def _circular_file(no: str) -> str | None:
    ix = load()
    f = next((f for f in ix.data["files"] if f.get("circular_no") == no and f["outcome"] == "accepted"), None)
    return f["file"] if f else None


def _circ_text(no: str, para: str) -> str:
    ix = load()
    f = _circular_file(no)
    c = ix.chunk(f, para) if f else None
    return c["text"] if c else ""


def _rupees(text: str) -> list[int]:
    return [int(x.replace(",", "")) for x in re.findall(r"₹\s?(\d{1,2}(?:,\d{2})*,\d{3}|\d+)", text)]


# ---- garages ------------------------------------------------------------------------------------------------------

def garage_status(garage_id: str, on: date | None = None) -> dict:
    """Manual 12.1: the register as of 1 November 2026, changed by the bulletins up to the date asked about.
    For an earlier date the status is rebuilt from dated bulletin events only."""
    ix = load()
    on = on or config.business_date()
    gid = garage_id.upper()
    reg = ix.data.get("garage_register", {})
    base = reg.get("garages", {}).get(gid)
    events = [e for e in ix.data.get("garage_events", []) if e["garage_id"] == gid]
    snap = d(reg.get("as_of", "2026-11-01"))
    sources: list[str] = []
    used: list[dict] = []
    if on >= snap:
        state = base["cashless"] if base else None
        if base:
            sources.append(f"{reg['file']}, sheet Network, row {base['row']}")
        for e in events:
            if snap < d(e["effective"]) <= on:
                state = e["state"] == "active"
                used.append(e)
    else:
        prior = [e for e in events if d(e["effective"]) <= on]
        if prior:
            state = prior[-1]["state"] == "active"
            used.append(prior[-1])
        else:
            later = [e for e in events if d(e["effective"]) > on]
            if later and later[0]["state"] == "active" and not base:
                state = False
            elif base:
                since = str(base.get("network_since") or "")
                joined = since and since[:7] <= on.isoformat()[:7]
                state = base["cashless"] and bool(joined)
                sources.append(f"{reg['file']}, sheet Network, row {base['row']}")
                if later:
                    used.append(later[0])
            else:
                state = None
    # A date that falls between a wrong published date and its correction is decided by the correction: cite it.
    for e in events:
        if e.get("stated_effective") and min(d(e["stated_effective"]), d(e["effective"])) <= on < max(d(e["stated_effective"]), d(e["effective"])):
            if e not in used:
                used.append(e)
    for e in used:
        sources.append(f"{e['source']}, {e['locator']}")
        if e.get("corrected_by"):
            sources.append(e["corrected_by"])
    return {"garage_id": gid, "cashless": state, "on": on, "events": used, "register": base,
            "sources": list(dict.fromkeys(sources)), "history": events}


# ---- intimation ---------------------------------------------------------------------------------------------------

def relief_41_applies(claim: dict) -> bool:
    """Circular 41: heavy-rainfall losses 20-30 November 2026 inclusive in Pune, Kolhapur and Satara (loss clock)."""
    if not _circular_file("2026/41"):
        return False
    loss = d(claim["loss_date"])
    return (claim.get("cause") in FLOOD_CAUSES and (claim.get("loss_city") or "").lower() in WEST3
            and date(2026, 11, 20) <= loss <= date(2026, 11, 30))


def intimation_check(claim: dict) -> dict:
    version = rules.wording_for_start(d(claim["start_date"])) or claim["wording_version"]
    w = rules.WORDINGS[version]
    loss, intim = d(claim["loss_date"]), d(claim["intimation_date"])
    days = (intim - loss).days
    sources = [f"{w.file}, clause F1", f"{w.file}, clause A2", "database: claims, policies"]
    if relief_41_applies(claim):
        on_time = days <= 30
        f41 = _circular_file("2026/41")
        sources = [f"{f41}, paragraph 2", f"{f41}, paragraph 1"] + sources
        expl = (f"Yes. The loss on {human(loss)} in {claim['loss_city']} was caused by heavy rainfall within the "
                f"20–30 November 2026 relief period, so circular LS/CL/2026/41 (a scanned circular) allows 30 days instead of "
                f"the {w.intimation_limit} in clause F1 of wording {version}. It was intimated on {human(intim)}, "
                f"{days} days after the loss.") if on_time else (
                f"No. Even with the 30-day relief in circular LS/CL/2026/41, intimation on {human(intim)} was {days} days "
                "after the loss. It is referred to a Claims Manager (SOP section 3).")
        return {"on_time": on_time, "days": days, "limit": "30 days", "sources": sources, "explanation": expl,
                "version": version}
    limit_days = 7 if w.intimation_limit == "7 days" else 2
    if limit_days == 2:
        on_time = days <= 1 if days >= 0 else True
        hourly = days == 2
    else:
        on_time = days <= 7
        hourly = False
    if on_time:
        expl = (f"Yes. Wording {version} (clause F1) allows {w.intimation_limit}; the loss was on {human(loss)} and "
                f"it was intimated on {human(intim)}.")
    elif hourly:
        expl = (f"Probably not. Wording {version} allows 48 hours; the records give dates only ({human(loss)} to "
                f"{human(intim)}), so the exact hours need checking. A late claim is referred to a Claims Manager.")
    else:
        expl = (f"No. Wording {version} (clause F1) allows {w.intimation_limit}, but it was intimated on {human(intim)}, "
                f"{days} days after the loss on {human(loss)}. A late intimation is referred to a Claims Manager, who may "
                "accept the delay; it does not by itself change the amount payable.")
    return {"on_time": on_time and not hourly, "days": days, "limit": w.intimation_limit, "sources": sources,
            "explanation": expl, "version": version}


# ---- approval authority -------------------------------------------------------------------------------------------

def circular_44_applies(claim: dict, approval_on: date | None = None) -> bool:
    """Circular 44: flood/heavy-rainfall claims intimated 1 Dec 2026 to 30 Jan 2027, handled by West-3 desks
    (loss city used as the proxy for the handling desk), approvals on or after 11 Dec 2026."""
    if not _circular_file("2026/44"):
        return False
    approval_on = approval_on or config.business_date()
    intim = d(claim["intimation_date"])
    return (claim.get("cause") in FLOOD_CAUSES and (claim.get("loss_city") or "").lower() in WEST3
            and date(2026, 12, 1) <= intim < date(2027, 1, 31) and approval_on >= date(2026, 12, 11))


def approval_authority(claim: dict, payable: int, total_loss: bool = False) -> dict:
    sources = [f"{SOP}, section 5", f"{MANUAL}, section 8.2", "database: claims, policies, claim_items"]
    if total_loss:
        return {"role": "Head of Claims", "sources": [f"{MANUAL}, section 8.3", f"{SOP}, section 5"] + sources[2:],
                "explanation": "Every constructive total loss goes to the Head of Claims (Manual 8.3, SOP section 5)."}
    exec_limit = 150_000
    note = "SOP section 5: a Claims Executive approves up to ₹1,50,000 and a Claims Manager up to ₹5,00,000."
    if circular_44_applies(claim):
        text = _circ_text("2026/44", "paragraph 2")
        amounts = _rupees(text)
        if amounts:
            exec_limit = amounts[0]
            f44 = _circular_file("2026/44")
            sources = [f"{f44}, paragraph 2", f"{f44}, paragraph 1"] + sources
            note = (f"Scanned circular LS/CL/2026/44 lowers the Claims Executive limit to ₹{exec_limit:,} for flood claims "
                    f"in Region West-3 intimated from 1 December 2026 (this claim: {claim['loss_city']}, intimated "
                    f"{human(claim['intimation_date'])}).").replace("₹100,000", "₹1,00,000")
    role = rules.approval_role(payable, exec_limit)
    label = {"claims_executive": "Claims Executive", "claims_manager": "Claims Manager", "head_of_claims": "Head of Claims"}[role]
    return {"role": label, "limit": exec_limit, "sources": sources, "explanation": note}


# ---- photo assessment ---------------------------------------------------------------------------------------------

def photo_limit(on: date | None = None, cause: str = "collision", loss_city: str | None = None,
                loss_date: date | None = None) -> dict:
    """SOP section 4 (₹50,000) as varied by the circular chain on the date the survey is assigned (Manual 4.2):
    33 raised collision to ₹75,000 from 15 Sep 2026, 36 withdrew it from 20 Oct 2026, 43 set ₹60,000 for collision
    claims from 14 Dec 2026. Circular 41 lets West-3 rainfall losses of 20-30 Nov settle on photos up to ₹50,000."""
    on = on or config.business_date()
    limit, sources, expl = 50_000, [f"{SOP}, section 4"], "SOP section 4 sets ₹50,000."
    f33, f36, f43 = _circular_file("2026/33"), _circular_file("2026/36"), _circular_file("2026/43")
    if cause == "collision":
        chain = []
        c33 = _circ_text("2026/33", "paragraph 1")
        if c33 and date(2026, 9, 15) <= on:
            withdrawn = bool(f36) and on >= date(2026, 10, 20)
            chain.append("circular 33 raised it to ₹75,000 from 15 September 2026" +
                         (", but circular 36 withdrew that from 20 October 2026" if withdrawn else ""))
            if not withdrawn:
                limit, sources = 75_000, [f"Circular_LS-CL-2026-33_scanned.pdf, paragraph 1"]
        c43 = _circ_text("2026/43", "paragraph 1")
        if c43 and on >= date(2026, 12, 14):
            amounts = _rupees(c43)
            limit = amounts[0] if amounts else 60_000
            sources = [f"{f43}, paragraph 1"]
            chain.append(f"circular 43 sets ₹{limit:,} for collision claims from 14 December 2026")
            if f36:
                sources += [f"{f36}, paragraph 1"]
        if chain:
            expl = "SOP section 4 set ₹50,000; " + "; ".join(chain) + "."
    elif cause in FLOOD_CAUSES and loss_city and loss_city.lower() in WEST3 and loss_date and \
            date(2026, 11, 20) <= d(loss_date) <= date(2026, 11, 30) and _circular_file("2026/41"):
        limit = 50_000
        sources = [f"{_circular_file('2026/41')}, paragraph 3"]
        expl = "Circular 41 paragraph 3: rainfall losses of 20–30 November 2026 in West-3 may settle on photographs up to an assessed payable of ₹50,000."
    sources.append(f"{MANUAL}, section 4.2")
    return {"limit": limit, "sources": sources, "explanation": expl, "on": on}


# ---- towing -------------------------------------------------------------------------------------------------------

def towing_limit(city: str | None, loss: date | None = None) -> dict:
    """Manual 7.3, Metro City per definition 1.14, revised outside Metro Cities by endorsement E-07 from
    1 November 2026 (E-05 was withdrawn; E-09 is only proposed and has no effect)."""
    loss = loss or config.business_date()
    ix = load()
    endorsements = {e["no"]: e for e in ix.data.get("endorsements", [])}
    metro = (city or "").lower() in METRO
    sources = [f"{MANUAL}, section 7.3", f"{MANUAL}, section 1.14"]
    if metro:
        amount = 3000
        e9 = endorsements.get("E-09")
        note = ""
        if e9 and e9["status"] != "approved":
            note = " Endorsement E-09 would raise it to ₹4,000 from 1 January 2027, but it is only proposed and has no effect."
            sources.append(f"{MANUAL}, Annexure C, endorsement E-09")
        expl = (f"{city.title()} is a Metro City under definition 1.14, so section 7.3 allows up to ₹3,000 per claim "
                f"for towing, in addition to the repair amount and with no deductible.{note}")
        return {"amount": amount, "sources": sources[:1] + [f"{MANUAL}, Annexure C"] + sources[1:], "explanation": expl}
    amount, which = 1500, None
    e7, e5 = endorsements.get("E-07"), endorsements.get("E-05")
    if e7 and e7["status"] == "approved" and loss >= d(e7["effective"]):
        amount, which = 2500, "E-07"
    elif e5 and e5["status"] in ("approved", "withdrawn") and d(e5["effective"]) <= loss < d(e5.get("withdrawn") or "9999-12-31"):
        amount, which = 2000, "E-05"
    place = f"{city.title()} is not" if city else "The place is not"
    expl = f"{place} a Metro City under definition 1.14 (only Mumbai, Delhi, Bengaluru, Chennai, Kolkata and Hyderabad), so the non-metro towing limit applies"
    if which == "E-07":
        expl += (": section 7.3 said ₹1,500, but endorsement E-07 in Annexure C revised it to ₹2,500 per claim from "
                 "1 November 2026.")
        sources = [f"{MANUAL}, Annexure C, endorsement E-07"] + sources
    else:
        expl += f": ₹{amount:,} per claim under section 7.3" + (f" as amended by {which}." if which else ".")
    return {"amount": amount, "sources": sources, "explanation": expl}


# ---- complaints ---------------------------------------------------------------------------------------------------

def complaint_deadline(raised: date) -> dict:
    """Grievance policy R2: resolve within 14 days; Manual 11.2: a complaint on a recorded call is raised on the
    date of the call."""
    due = raised + timedelta(days=14)
    return {"due": due, "sources": [f"{rules.GRIEVANCE_FILE}, clause R2", f"{MANUAL}, section 11.2"]}

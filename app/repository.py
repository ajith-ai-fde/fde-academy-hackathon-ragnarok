"""Read-only access to the LaneSure claims snapshot.

Every query is a reviewed SELECT template with bound values. There is no generated SQL. Each call opens its own
connection in SQLite read-only mode with query_only set, so the assistant cannot change the database even by mistake.
Payments and items are aggregated in their own queries, never joined together, so totals are never multiplied.
"""
from __future__ import annotations

import re
import sqlite3
import time
from contextlib import contextmanager
from typing import Any, Iterator

from . import config

CLAIM_RE = re.compile(r"\bCL-\d{2}-\d{7}\b", re.I)
POLICY_RE = re.compile(r"\bLS-PC-\d{2}-\d{6}\b", re.I)
GARAGE_RE = re.compile(r"\bG-\d{3}\b", re.I)
CUSTOMER_RE = re.compile(r"^CU-\d{5}$")
STAFF_RE = re.compile(r"^ST-\d{3}$")

OPEN_STATUSES = ("intimated", "surveyed", "assessed", "referred", "approved")
STATUSES = OPEN_STATUSES + ("settled", "rejected")
_QUERY_BUDGET_S = 2.0


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    uri = f"file:{config.db_path()}?mode=ro&immutable=1"
    con = sqlite3.connect(uri, uri=True, timeout=2, check_same_thread=False)
    try:
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA query_only = ON")
        if hasattr(con, "enable_load_extension"):
            con.enable_load_extension(False)
        deadline = time.monotonic() + _QUERY_BUDGET_S
        con.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10_000)
        yield con
    finally:
        con.close()


def _all(sql: str, args: tuple = ()) -> list[dict[str, Any]]:
    with connect() as con:
        return [dict(r) for r in con.execute(sql, args).fetchall()]


def _one(sql: str, args: tuple = ()) -> dict[str, Any] | None:
    rows = _all(sql, args)
    return rows[0] if rows else None


def norm_id(raw: str) -> str:
    return raw.strip().upper()


# ---- people -------------------------------------------------------------------------------------------------------

def staff(staff_id: str) -> dict | None:
    return _one("SELECT staff_id, full_name, role, city, email FROM staff WHERE staff_id = ?", (norm_id(staff_id),))


def staff_by_role(role: str) -> list[dict]:
    return _all("SELECT staff_id, full_name, role, city FROM staff WHERE role = ? ORDER BY staff_id", (role,))


def customer(customer_id: str) -> dict | None:
    return _one("SELECT customer_id, full_name, phone, email, city, preferred_language FROM customers "
                "WHERE customer_id = ?", (norm_id(customer_id),))


def customers_by_name(full_name: str) -> list[dict]:
    return _all("SELECT customer_id, full_name, city FROM customers WHERE lower(full_name) = lower(?)",
                (full_name.strip(),))


# ---- policies and claims ------------------------------------------------------------------------------------------

_CLAIM_COLS = ("c.claim_no, c.policy_no, c.loss_date, c.intimation_date, c.cause, c.loss_city, c.garage_id, c.mode, "
               "c.status, c.estimate_amount, c.payable_amount, c.approver_id, c.rejection_reason, c.fraud_flag, "
               "c.last_updated, p.customer_id, p.start_date, p.end_date, p.wording_version, p.make, p.model, "
               "p.engine_cc, p.registration_no, p.registration_date, p.idv, p.voluntary_deductible, p.addons, "
               "p.ncb_pct")


def claim(claim_no: str) -> dict | None:
    return _one(f"SELECT {_CLAIM_COLS} FROM claims c JOIN policies p ON p.policy_no = c.policy_no "
                "WHERE c.claim_no = ?", (norm_id(claim_no),))


def policy(policy_no: str) -> dict | None:
    return _one("SELECT policy_no, customer_id, start_date, end_date, wording_version, make, model, engine_cc, "
                "registration_no, registration_date, idv, voluntary_deductible, addons, ncb_pct, channel "
                "FROM policies WHERE policy_no = ?", (norm_id(policy_no),))


def customer_policies(customer_id: str) -> list[dict]:
    return _all("SELECT policy_no, start_date, end_date, wording_version, make, model, addons FROM policies "
                "WHERE customer_id = ? ORDER BY start_date", (norm_id(customer_id),))


def customer_claims(customer_id: str, open_only: bool = False) -> list[dict]:
    sql = (f"SELECT {_CLAIM_COLS} FROM claims c JOIN policies p ON p.policy_no = c.policy_no "
           "WHERE p.customer_id = ?")
    args: tuple = (norm_id(customer_id),)
    if open_only:
        sql += f" AND c.status IN ({','.join('?' * len(OPEN_STATUSES))})"
        args += OPEN_STATUSES
    return _all(sql + " ORDER BY c.intimation_date, c.claim_no", args)


def policy_claims(policy_no: str) -> list[dict]:
    """All claims on one policy, oldest intimation first. Used for the two-claim add-on limit."""
    return _all("SELECT claim_no, loss_date, intimation_date, status FROM claims WHERE policy_no = ? "
                "ORDER BY intimation_date, claim_no", (norm_id(policy_no),))


def claim_items(claim_no: str) -> list[dict]:
    return _all("SELECT item_id, part_name, material, category, action, part_cost, labour_cost FROM claim_items "
                "WHERE claim_no = ? ORDER BY item_id", (norm_id(claim_no),))


def payments(claim_no: str) -> list[dict]:
    return _all("SELECT payment_id, paid_on, amount, paid_to, reference FROM payments WHERE claim_no = ? "
                "ORDER BY paid_on", (norm_id(claim_no),))


def surveys(claim_no: str, as_of: str | None = None) -> list[dict]:
    """Surveys on a claim. A survey dated after the business date is a record flaw, kept out by default."""
    as_of = as_of or config.business_date().isoformat()
    return _all("SELECT survey_id, surveyor_id, survey_type, survey_date, remarks FROM surveys "
                "WHERE claim_no = ? AND survey_date <= ? ORDER BY survey_date", (norm_id(claim_no), as_of))


def future_surveys(claim_no: str, as_of: str | None = None) -> list[dict]:
    as_of = as_of or config.business_date().isoformat()
    return _all("SELECT survey_id, survey_type, survey_date FROM surveys WHERE claim_no = ? AND survey_date > ?",
                (norm_id(claim_no), as_of))


def grievances_for_claim(claim_no: str) -> list[dict]:
    return _all("SELECT grievance_id, customer_id, raised_on, channel, status FROM grievances WHERE claim_no = ?",
                (norm_id(claim_no),))


# ---- aggregates (allowlisted filters only) ------------------------------------------------------------------------

def count_claims(status: str | None = None, loss_city: str | None = None, cause: str | None = None) -> int:
    where, args = [], []
    if status:
        if status not in STATUSES:
            raise ValueError("unknown status")
        where.append("status = ?")
        args.append(status)
    if loss_city:
        where.append("lower(loss_city) = lower(?)")
        args.append(loss_city)
    if cause:
        where.append("cause = ?")
        args.append(cause)
    sql = "SELECT COUNT(*) AS n FROM claims" + (" WHERE " + " AND ".join(where) if where else "")
    return int(_one(sql, tuple(args))["n"])


def loss_cities() -> list[str]:
    return [r["loss_city"] for r in _all("SELECT DISTINCT loss_city FROM claims WHERE loss_city IS NOT NULL")]


def daily_intimations(loss_city: str, start: str, end: str) -> list[dict]:
    """Claims intimated per day in one loss city, inclusive dates. Missing days are filled by the caller."""
    return _all("SELECT intimation_date AS day, COUNT(*) AS n FROM claims WHERE lower(loss_city) = lower(?) "
                "AND intimation_date BETWEEN ? AND ? GROUP BY intimation_date ORDER BY intimation_date",
                (loss_city, start, end))


# ---- garages ------------------------------------------------------------------------------------------------------

def garage(garage_id: str) -> dict | None:
    return _one("SELECT garage_id, name, city, city_tier, rating FROM garages WHERE garage_id = ?",
                (norm_id(garage_id),))


def garages_by_name(name: str) -> list[dict]:
    return _all("SELECT garage_id, name, city, city_tier FROM garages WHERE lower(name) = lower(?) "
                "ORDER BY garage_id", (name.strip(),))


def all_garages() -> list[dict]:
    return _all("SELECT garage_id, name, city, city_tier FROM garages ORDER BY garage_id")


def fingerprint() -> str:
    """Cheap identity of the snapshot, so a changed DATA_DIR is noticed."""
    import hashlib
    h = hashlib.sha256()
    with open(config.db_path(), "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()[:16]

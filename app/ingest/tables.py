"""Workbooks: read formulas, evaluate the small verified subset (ROUND, *, /, +, -, cell and cross-sheet refs),
and keep sheet visibility. A very hidden sheet marked superseded is inventoried but never used as evidence."""
from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from .documents import Unit

REF = re.compile(r"(?:(?P<sheet>[A-Za-z_][\w]*|'[^']+')!)?\$?(?P<col>[A-Z]{1,2})\$?(?P<row>\d+)")


class FormulaError(Exception):
    pass


def _cell(wb, sheet: str, col: str, row: int, depth: int):
    ws = wb[sheet.strip("'")]
    v = ws[f"{col}{row}"].value
    return evaluate(wb, sheet.strip("'"), v, depth + 1)


def evaluate(wb, sheet: str, value, depth: int = 0):
    if depth > 16:
        raise FormulaError("reference chain too deep or cyclic")
    if not (isinstance(value, str) and value.startswith("=")):
        return value
    expr = value[1:].strip()
    m = re.fullmatch(r"ROUND\((.+),\s*(-?\d+)\)", expr, re.I)
    if m:
        inner = Decimal(str(_arith(wb, sheet, m.group(1), depth)))
        places = int(m.group(2))
        q = Decimal(1).scaleb(-places)
        out = inner.quantize(q, rounding=ROUND_HALF_UP)
        return int(out) if places <= 0 else float(out)
    return _arith(wb, sheet, expr, depth)


def _arith(wb, sheet: str, expr: str, depth: int):
    tokens = []
    pos = 0

    def repl(m):
        val = _cell(wb, m.group("sheet") or sheet, m.group("col"), int(m.group("row")), depth)
        if not isinstance(val, (int, float)):
            raise FormulaError(f"non-numeric reference {m.group(0)}")
        tokens.append(Decimal(str(val)))
        return f"__v{len(tokens) - 1}__"

    safe = REF.sub(repl, expr)
    if re.search(r"[^\d\s.+\-*/()_v]", safe):
        raise FormulaError(f"unsupported expression: {expr}")
    py = re.sub(r"__v(\d+)__", lambda m: f"D('{tokens[int(m.group(1))]}')", safe)
    py = re.sub(r"(?<![\w'.])(\d+(?:\.\d+)?)(?![\w'])", r"D('\1')", py)
    try:
        return float(eval(py, {"__builtins__": {}}, {"D": Decimal}))    # noqa: S307 - whitelisted grammar only
    except Exception as e:  # pragma: no cover
        raise FormulaError(str(e)) from e


def parse_workbook(path: Path) -> tuple[list[Unit], dict]:
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=False)
    units: list[Unit] = []
    sheets = {}
    errors = []
    for ws in wb.worksheets:
        state = ws.sheet_state
        rows = [r for r in ws.iter_rows() if any(c.value is not None for c in r)]
        text_rows = [" ".join(str(c.value) for c in r if c.value is not None) for r in rows]
        superseded = state == "veryHidden" or any("superseded" in t.lower() for t in text_rows[-2:]) \
            or "superseded" in ws.title.lower()
        sheets[ws.title] = {"state": state, "superseded": superseded, "rows": len(rows)}
        if superseded:
            continue
        header = None
        for r in rows:
            vals = []
            for c in r:
                v = c.value
                if isinstance(v, str) and v.startswith("="):
                    try:
                        v = evaluate(wb, ws.title, v)
                    except FormulaError as e:
                        errors.append(f"{ws.title}!{c.coordinate}: {e}")
                        v = None
                vals.append(v)
            if header is None and all(isinstance(v, str) for v in vals if v is not None) and len([v for v in vals if v]) >= 2:
                header = [str(v) if v is not None else "" for v in vals]
                continue
            if header and any(v is not None for v in vals[1:]):
                pairs = [f"{h}: {_fmt(v)}" for h, v in zip(header, vals) if v is not None and h]
                units.append(Unit(f"sheet {ws.title}, row {r[0].row}", f"{ws.title}. " + "; ".join(pairs)))
            elif any(v is not None for v in vals):
                units.append(Unit(f"sheet {ws.title}, row {r[0].row}", f"{ws.title}. " + " ".join(_fmt(v) for v in vals if v is not None)))
    return units, {"sheets": sheets, "formula_errors": errors}


def _fmt(v) -> str:
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def workbook_table(path: Path, sheet: str) -> list[dict]:
    """Rows of one sheet as dicts keyed by its header, with formulas evaluated."""
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=False)
    ws = wb[sheet]
    rows = [r for r in ws.iter_rows() if any(c.value is not None for c in r)]
    out, header = [], None
    for r in rows:
        vals = []
        for c in r:
            v = c.value
            if isinstance(v, str) and v.startswith("="):
                try:
                    v = evaluate(wb, ws.title, v)
                except FormulaError:
                    v = None
            vals.append(v)
        if header is None:
            if all(isinstance(v, str) for v in vals if v is not None) and len([v for v in vals if v]) >= 2:
                header = [str(v or "") for v in vals]
            continue
        out.append({h: v for h, v in zip(header, vals) if h} | {"_row": r[0].row})
    return out

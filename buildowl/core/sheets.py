"""Reading typed cells of a user's workbook (openpyxl), for the Excel importers.

Columns are found by header text, so nothing depends on cell positions. A sheet is read
twice: as written (formulas visible) and with the values Excel stored for them."""

from __future__ import annotations

import warnings
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import IO, Any

import openpyxl
from openpyxl.workbook import Workbook
from openpyxl.worksheet.worksheet import Worksheet

from buildowl.calc import round_money
from buildowl.core.text import normalize_key

type Columns = Mapping[str, tuple[str, ...]]  # field -> accepted header texts


class WorkbookFormatError(ValueError):
    pass


@dataclass
class Row:
    line: int
    values: dict[str, Any]  # entered values (formulas removed)
    cached: dict[str, Any]  # Excel's computed values


def open_workbook(path: Path | IO[bytes]) -> tuple[Workbook, Workbook]:
    """(as written, computed values)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # print-area definitions openpyxl cannot parse
        return openpyxl.load_workbook(path), openpyxl.load_workbook(path, data_only=True)


def is_formula(value: Any) -> bool:
    return isinstance(value, str) and value.startswith("=")


def blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def header_map(ws: Worksheet, sheet: str, columns: Columns) -> tuple[int, dict[str, int]]:
    """(header row, field -> column); the header row holds a text of the first field."""
    wanted = {f: [normalize_key(h) for h in hs] for f, hs in columns.items()}
    first = next(iter(wanted.values()))
    for r in range(1, 15):
        headers = {
            normalize_key(c.value): c.column
            for c in ws[r]
            if not blank(c.value) and isinstance(c.column, int)
        }
        if any(h in headers for h in first):
            return r, {
                f: next(headers[h] for h in hs if h in headers)
                for f, hs in wanted.items()
                if any(h in headers for h in hs)
            }
    raise WorkbookFormatError(f"{sheet}: header row not found")


def read_rows(
    ws: Worksheet, cached_ws: Worksheet, sheet: str, columns: Columns, key: str
) -> list[Row]:
    """Rows whose `key` column is filled."""
    header, cols = header_map(ws, sheet, columns)
    if key not in cols:
        raise WorkbookFormatError(f"{sheet}: column for {key!r} not found")
    rows: list[Row] = []
    for r in range(header + 1, ws.max_row + 1):
        if blank(ws.cell(r, cols[key]).value) and blank(cached_ws.cell(r, cols[key]).value):
            continue
        values = {f: ws.cell(r, c).value for f, c in cols.items()}
        values = {f: (None if is_formula(v) else v) for f, v in values.items()}
        cached = {f: cached_ws.cell(r, c).value for f, c in cols.items()}
        rows.append(Row(r, values, cached))
    return rows


def decimal_cell(value: Any) -> Decimal:
    """Exact Decimal of a typed cell: repr() is the shortest round-trip of the typed float."""
    if isinstance(value, float):
        return Decimal(repr(value))
    return Decimal(str(value).strip().replace(" ", ""))


def money_cell(value: Any) -> Decimal | None:
    return None if blank(value) else round_money(decimal_cell(value))


def computed_money(value: Any) -> Decimal | None:
    """An amount Excel calculated; texts (an empty formula result, an error) are None."""
    return None if isinstance(value, str) else money_cell(value)


def number_or_none(value: Any) -> Decimal | None:
    """`money_cell` for hand-typed columns: None also when the text is not a number."""
    try:
        return money_cell(value)
    except InvalidOperation:
        return None


def text_cell(value: Any) -> str | None:
    if blank(value):
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value).strip()


def date_cell(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    return value if isinstance(value, date) else None

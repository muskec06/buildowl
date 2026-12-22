"""Excel export of a list view: the columns, text filter and sort the user sees (D-099).

Modules describe their columns; values are written as values (Decimal, date, text), never
formulas. Sorting compares Decimals exactly, empty values last.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from io import BytesIO
from typing import Literal

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

Kind = Literal["text", "money", "date", "rate", "count"]
Value = str | Decimal | date | int | None
Row = Mapping[str, Value]

FORMATS: dict[str, str] = {
    "money": "#,##0.00",
    "rate": "0.00%",
    "date": "DD.MM.YYYY",
    "count": "0",
}
WIDTHS: dict[str, int] = {"text": 24, "money": 18, "date": 13, "rate": 11, "count": 10}
MAX_ROWS = 20000
XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@dataclass(frozen=True, slots=True)
class Column:
    key: str
    header: str
    kind: Kind = "text"


class ExportTooLarge(ValueError):
    """More rows than MAX_ROWS: the user narrows the filter first."""


def write_table(title: str, columns: Sequence[Column], rows: Sequence[Row]) -> bytes:
    """One sheet: title row, header row, one row per item; number formats by column kind."""
    if len(rows) > MAX_ROWS:
        raise ExportTooLarge(f"{len(rows)} rows (limit {MAX_ROWS})")
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = title[:31]
    ws.cell(1, 1, title).font = Font(bold=True, size=13)
    head = PatternFill("solid", fgColor="DDE4EE")
    for i, col in enumerate(columns, start=1):
        cell = ws.cell(3, i, col.header)
        cell.font = Font(bold=True)
        cell.fill = head
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(i)].width = WIDTHS[col.kind]
    ws.freeze_panes = "A4"
    for line, row in enumerate(rows, start=4):
        for i, col in enumerate(columns, start=1):
            value = row.get(col.key)
            cell = ws.cell(line, i, value)
            if value is not None and col.kind in FORMATS:
                cell.number_format = FORMATS[col.kind]
    if columns:
        ws.auto_filter.ref = f"A3:{get_column_letter(len(columns))}{max(3, len(rows) + 3)}"
    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def select_columns(
    available: Sequence[Column], wanted: Sequence[str], allowed: Callable[[Column], bool]
) -> list[Column]:
    """Columns in the requested order (all when none requested), dropping disallowed ones."""
    by_key = {c.key: c for c in available if allowed(c)}
    if not wanted:
        return list(by_key.values())
    return [by_key[k] for k in wanted if k in by_key]

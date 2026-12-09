"""Excel export of a list view: the columns, text filter and sort the user sees (D-099).

Modules describe their columns; values are written as values (Decimal, date, text), never
formulas. Sorting compares Decimals exactly, empty values last.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from io import BytesIO
from typing import Literal

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from buildowl.core.text import normalize_key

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


def _text(value: Value) -> str:
    return "" if value is None else str(value)


def matches(row: Row, columns: Sequence[Column], text: str) -> bool:
    """The web list's text filter: every word appears in some visible column (case-folded)."""
    words = normalize_key(text).split()
    cells = [normalize_key(_text(row.get(c.key))) for c in columns]
    return all(any(w in cell for cell in cells) for w in words)


def _sort_key(value: Value, desc: bool) -> tuple[int, Value]:
    # (empty last regardless of direction, comparable value)
    return (0 if desc else 1, None) if value is None else (1 if desc else 0, value)


def apply_view(
    rows: Iterable[Row],
    columns: Sequence[Column],
    text: str | None = None,
    sort: Sequence[tuple[str, bool]] = (),
) -> list[Row]:
    """Filter by `text`, then sort by (column key, descending) pairs, first pair first."""
    out = [r for r in rows if not text or matches(r, columns, text)]
    kinds = {c.key: c.kind for c in columns}
    for key, desc in reversed(sort):
        if key not in kinds:
            continue
        text_sort = kinds[key] == "text"

        def sort_key(
            r: Row, key: str = key, desc: bool = desc, text_sort: bool = text_sort
        ) -> tuple[int, Value]:
            v = r.get(key)
            return _sort_key(normalize_key(v) if text_sort and isinstance(v, str) else v, desc)

        out.sort(key=sort_key, reverse=desc)
    return out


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

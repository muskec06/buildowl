"""A list of the web as an Excel file: the columns, text filter and sort the user sees
(D-099, D-165).

A module gives its columns (ids as in the web DataTable), a title key and one row per record
with values as shown. Lists the database filters and sorts (core/listing.py) come in their
final order; the short ones the browser arranges pass `view` and are arranged here.
Without `core.amounts.read` money columns are left out (D-076).
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Collection, Mapping, Sequence
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.i18n import translate
from buildowl.core.listing import ListView
from buildowl.core.models import CostCode, Location, Party
from buildowl.core.text import normalize_key
from buildowl.core.xlsx import (
    MAX_ROWS,
    Column,
    ExportTooLarge,
    Kind,
    Row,
    Value,
    select_columns,
    write_table,
)

type Spec = Mapping[str, tuple[str, Kind]]  # column id -> (i18n key of the header, kind)

FETCH = MAX_ROWS + 1  # rows to ask a service for, so that `limited` can tell "too many"
_ALPHABET = {c: i for i, c in enumerate("ABCÇDEFGĞHIİJKLMNOÖPQRSŞTUÜVWXYZ")}


def limited[T](found: Sequence[T]) -> Sequence[T]:
    if len(found) > MAX_ROWS:
        raise ExportTooLarge(f"more than {MAX_ROWS} rows")
    return found


async def names(
    session: AsyncSession,
    model: type[Party] | type[CostCode] | type[Location],
    ids: Collection[uuid.UUID | None],
) -> dict[uuid.UUID | None, str]:
    """id -> name, for the reference columns."""
    wanted = {i for i in ids if i is not None}
    if not wanted:
        return {}
    rows = await session.execute(select(model.id, model.name).where(model.id.in_(wanted)))
    return {i: n for i, n in rows}


def _searched(value: Value) -> str:
    if value is None:
        return ""
    if isinstance(value, Decimal):
        english = f"{value:,.2f}"
        turkish = english.translate(str.maketrans(",.", ".,"))
        return f"{value} {english} {turkish}"
    if isinstance(value, date):
        return f"{value:%d.%m.%Y} {value.isoformat()}"
    return normalize_key(value)


def _order(value: Value) -> Any:
    """Decimals exactly, texts in Turkish alphabet order."""
    if isinstance(value, str):
        return [(1, _ALPHABET[c]) if c in _ALPHABET else (0, ord(c)) for c in normalize_key(value)]
    return value


def arrange(rows: Sequence[Row], columns: Collection[str], view: ListView) -> list[Row]:
    """Every word of `q` in some column; then the sort, empty values last."""
    words = normalize_key(view.q or "").split()
    out = [r for r in rows if all(any(w in _searched(r.get(c)) for c in columns) for w in words)]
    for item in reversed(view.sort or []):
        name, _, direction = item.partition(":")
        if name not in columns:
            continue
        filled = [r for r in out if r.get(name) is not None]
        empty = [r for r in out if r.get(name) is None]
        filled.sort(key=lambda r: _order(r.get(name)), reverse=direction == "desc")
        out = filled + empty
    return out


async def list_xlsx(
    title: str,
    spec: Spec,
    rows: Sequence[Row],
    *,
    columns: Sequence[str] | None,
    amounts: bool,
    lang: str,
    view: ListView | None = None,
) -> bytes:
    """`columns`: the visible ones in order; None or empty = all."""
    available = [
        Column(key, translate(label, lang), kind)
        for key, (label, kind) in spec.items()
        if amounts or kind != "money"
    ]
    cols = select_columns(available, columns or [], lambda _: True)
    if view is not None:
        rows = arrange(rows, [c.key for c in available], view)
    # In a thread: a long list takes seconds and must not hold up everybody's requests.
    return await asyncio.to_thread(write_table, translate(title, lang), cols, rows)

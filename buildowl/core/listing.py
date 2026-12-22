"""Text filter and sort of a list, done by the database (D-153).

A list's filter model extends `ListView`; its service names the columns the web list shows and
hands the query to `list_page`. The Excel export of the list goes through the same service, so
both show the same rows in the same order.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field
from sqlalchemy import ColumnElement, Select, SQLColumnExpression, String, case, cast, func

from buildowl.core.i18n import translate
from buildowl.core.text import normalize_key

COLLATION = "tr-x-icu"
STATUSES = ("draft", "pending", "approved", "cancelled")
# A page starts after a (changed_at, id) in the usual order, or at a row number when sorted.
Start = tuple[datetime, uuid.UUID] | int


class ListView(BaseModel):
    """Query parameters every such list takes besides its own filters."""

    q: str | None = Field(default=None, max_length=200, description="every word in some column")
    sort: list[str] | None = Field(
        default=None, max_length=10, description='"<column>" or "<column>:desc", first wins'
    )
    lang: Literal["tr", "en"] = "tr"


@dataclass(frozen=True, slots=True)
class ListColumn:
    """`labels`: stored value -> i18n key of the text shown for it."""

    expr: SQLColumnExpression[Any]
    kind: Literal["text", "date", "money", "count"] = "text"
    labels: Mapping[Any, str] = field(default_factory=dict[Any, str])

    def shown(self, lang: str) -> SQLColumnExpression[Any]:
        if not self.labels:
            return self.expr
        return case(
            *((self.expr == value, translate(key, lang)) for value, key in self.labels.items()),
            else_=cast(self.expr, String),
        )

    def searched(self, lang: str) -> ColumnElement[Any]:
        """Text a typed word is looked up in: as shown on screen, and as stored."""
        if self.kind == "date":
            return func.to_char(self.expr, "DD.MM.YYYY YYYY-MM-DD")
        if self.kind == "money":
            english = func.to_char(self.expr, "FM999,999,999,999,999,990.00")
            turkish = func.translate(english, ",.", ".,")
            return func.concat_ws(" ", cast(self.expr, String), english, turkish)
        return cast(self.shown(lang), String)


def status_column(expr: SQLColumnExpression[Any]) -> ListColumn:
    """Status of a document."""
    return ListColumn(expr, labels={s: f"status.{s}" for s in STATUSES})


def list_page[S: Select[*tuple[Any, ...]]](
    query: S,
    view: ListView,
    columns: Mapping[str, ListColumn],
    *,
    changed: SQLColumnExpression[Any],
    key: SQLColumnExpression[Any],
    after: Start | None,
    limit: int,
    amounts: bool = True,
) -> S:
    """One page of `query`: newest change first, or the view's sort (empty values last).

    Without `amounts` (core.amounts.read) money columns neither match nor sort: the order of the
    rows would tell the hidden figures. Unknown columns are ignored, a saved view may name one.
    """
    usable = {k: c for k, c in columns.items() if amounts or c.kind != "money"}
    words = normalize_key(view.q or "").split()
    if words:
        cells = [c.searched(view.lang) for c in usable.values() if c.kind != "count"]
        text = func.upper(func.concat_ws("\n", *cells).collate(COLLATION))
        for word in words:
            query = query.where(text.contains(word, autoescape=True))
    order: list[ColumnElement[Any]] = []
    for item in view.sort or []:
        name, _, direction = item.partition(":")
        column = usable.get(name)
        if column is None:
            continue
        value = column.shown(view.lang)
        if column.kind == "text":
            value = cast(value, String).collate(COLLATION)
        order.append((value.desc() if direction == "desc" else value.asc()).nulls_last())
    if isinstance(after, int):
        query = query.offset(after)
    elif after is not None:
        query = query.where((changed < after[0]) | ((changed == after[0]) & (key < after[1])))
    return query.order_by(*order, changed.desc(), key.desc()).limit(limit)

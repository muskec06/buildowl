"""Project cost summary as an Excel sheet (rows in cost code tree order, then the
unassigned and total rows). Needs cost.read like the summary itself."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from decimal import Decimal

from buildowl.calc.cost import CostFigures
from buildowl.core.i18n import translate
from buildowl.core.models import CostCode
from buildowl.core.xlsx import Column, Row, write_table
from buildowl.modules.cost.service import ProjectCost

FIGURES = (
    "budget", "commitment", "actual", "remaining", "uncommitted", "forecast", "variance", "paid",
)  # fmt: skip
COLUMNS = (
    Column("code", "cost.export.code"),
    Column("name", "cost.export.name"),
    *(Column(f, f"cost.export.{f}", "money") for f in FIGURES),
)


def tree_order(codes: Sequence[CostCode]) -> list[tuple[CostCode, int]]:
    """Codes parent first, siblings by code, with their depth (parents outside the list
    count as roots)."""
    ids = {c.id for c in codes}
    children: dict[uuid.UUID | None, list[CostCode]] = {}
    for c in codes:
        parent = c.parent_id if c.parent_id in ids else None
        children.setdefault(parent, []).append(c)
    out: list[tuple[CostCode, int]] = []

    def walk(parent: uuid.UUID | None, depth: int) -> None:
        for c in sorted(children.get(parent, []), key=lambda x: x.code):
            out.append((c, depth))
            walk(c.id, depth + 1)

    walk(None, 0)
    return out


def _figures(f: CostFigures) -> dict[str, Decimal]:
    return {name: getattr(f, name) for name in FIGURES}


def to_xlsx(cost: ProjectCost, codes: Sequence[CostCode], *, locale: str = "tr") -> bytes:
    cols = [Column(c.key, translate(c.header, locale), c.kind) for c in COLUMNS]
    rows: list[Row] = [
        {"code": c.code, "name": "  " * depth + c.name, **_figures(cost.rolled[c.id])}
        for c, depth in tree_order(codes)
    ]
    if cost.unassigned is not None:
        rows.append({"name": translate("cost.export.unassigned", locale),
                     **_figures(cost.unassigned)})  # fmt: skip
    rows.append({"name": translate("cost.export.total", locale), **_figures(cost.totals)})
    return write_table(translate("cost.export.title", locale), cols, rows)

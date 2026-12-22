"""Budget lines out of a user's Excel file (D-166). Reads only: the lines fill the budget
form, and the user saves the draft there, so checks and audit are those of any budget.

Columns are found by header: cost code and amount are needed, the name is only shown. A row
that holds the sum of its sub-codes is a subtotal and left out; otherwise it would be counted
twice. The file's own total row, if there is one, is compared with the sum of the lines.
"""

from __future__ import annotations

import asyncio
import uuid
import zipfile
from collections import Counter
from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from io import BytesIO
from typing import Literal

from openpyxl.utils.exceptions import InvalidFileException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import round_money
from buildowl.calc.cost import budget_amount, budget_total
from buildowl.core.context import Conflict, ServiceContext, require
from buildowl.core.models import CostCode
from buildowl.core.sheets import (
    Columns,
    Row,
    WorkbookFormatError,
    blank,
    decimal_cell,
    open_workbook,
    read_rows,
    text_cell,
)
from buildowl.core.text import normalize_key
from buildowl.modules.cost.service import BUDGET_WRITE

COLUMNS: Columns = {
    "code": ("Gider türü kodu", "Maliyet kodu", "Gider türü", "Kod", "Cost code", "Code"),
    "amount": ("Bütçe", "Tutar", "Bütçe tutarı", "Tutar (KDV hariç)", "Bütçe (KDV hariç)",
               "Budget", "Amount"),
    "name": ("Ad", "Gider türü adı", "Açıklama", "Name", "Description"),
}  # fmt: skip
TOTALS = {"TOPLAM", "GENEL TOPLAM", "TOTAL", "GRAND TOTAL"}
MAX_LINES = 5000
MAX_UNPACKED = 100 * 1024 * 1024

State = Literal["ok", "subtotal", "code_missing", "code_unknown", "code_repeated",
                "amount_invalid"]  # fmt: skip


class UnreadableWorkbook(Conflict):
    """Not an Excel file, or no sheet with a cost code and an amount column."""

    code = "workbook_unreadable"


class BudgetRow(BaseModel):
    line: int
    code: str | None
    name: str | None
    cost_code_id: uuid.UUID | None
    amount: Decimal | None
    state: State


class BudgetSheet(BaseModel):
    """`total`: sum of the `ok` rows; `file_total`: the total row of the sheet, if any."""

    sheet: str
    rows: list[BudgetRow]
    total: Decimal
    file_total: Decimal | None


def _amount(row: Row) -> Decimal | None:
    typed, computed = row.values.get("amount"), row.cached.get("amount")
    if blank(computed) or isinstance(computed, bool):
        return None
    try:
        # A calculated amount is a float with a tail; a typed one is never rounded silently.
        value = decimal_cell(computed)
        return budget_amount(round_money(value) if blank(typed) else value)
    except (InvalidOperation, ValueError):
        return None


def _sheet(data: bytes) -> tuple[str, list[Row]]:
    try:
        with zipfile.ZipFile(BytesIO(data)) as packed:
            if sum(i.file_size for i in packed.infolist()) > MAX_UNPACKED:
                raise UnreadableWorkbook("too large when unpacked")
        written, computed = open_workbook(BytesIO(data))
    except (zipfile.BadZipFile, InvalidFileException, KeyError, ValueError, OSError) as error:
        raise UnreadableWorkbook("not an Excel workbook") from error
    for ws in written.worksheets:
        try:
            rows = read_rows(ws, computed[ws.title], ws.title, COLUMNS, "amount")
        except WorkbookFormatError:
            continue
        if len(rows) > MAX_LINES:
            raise UnreadableWorkbook(f"more than {MAX_LINES} rows")
        return ws.title, rows
    raise UnreadableWorkbook("no sheet with cost code and amount columns")


def _subtotals(rows: list[BudgetRow], parents: Mapping[uuid.UUID, uuid.UUID | None]) -> None:
    """Mark the rows whose amount is the sum of the counted rows below their cost code."""
    by_code = {r.cost_code_id: r for r in rows if r.state == "ok" and r.cost_code_id}

    def depth(code: uuid.UUID) -> int:
        n, parent = 0, parents.get(code)
        while parent is not None:
            n, parent = n + 1, parents.get(parent)
        return n

    below: dict[uuid.UUID, Decimal] = {}
    for code in sorted(by_code, key=depth, reverse=True):
        row = by_code[code]
        if code in below and row.amount == below[code]:
            row.state = "subtotal"
            continue
        parent = parents.get(code)
        while parent is not None:
            below[parent] = below.get(parent, Decimal(0)) + (row.amount or 0)
            parent = parents.get(parent)


async def read_budget(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID, data: bytes
) -> BudgetSheet:
    require(ctx, BUDGET_WRITE, project_id)
    sheet, found = await asyncio.to_thread(_sheet, data)
    codes = list(await session.scalars(select(CostCode).where(CostCode.org_id == ctx.org_id)))
    ids = {normalize_key(c.code): c for c in codes}
    times = Counter(normalize_key(c) for r in found if (c := text_cell(r.cached.get("code"))))
    file_total: Decimal | None = None
    rows: list[BudgetRow] = []
    for r in found:
        code, name = text_cell(r.cached.get("code")), text_cell(r.cached.get("name"))
        amount = _amount(r)
        if any(normalize_key(x or "") in TOTALS for x in (code, name)):
            file_total = amount
            continue
        match = ids.get(normalize_key(code or ""))
        state: State = "ok"
        if code is None:
            state = "code_missing"
        elif match is None:
            state = "code_unknown"
        elif times[normalize_key(code)] > 1:
            state = "code_repeated"
        elif amount is None:
            state = "amount_invalid"
        rows.append(BudgetRow(line=r.line, code=code, name=name or (match.name if match else None),
                              cost_code_id=match.id if match else None, amount=amount,
                              state=state))  # fmt: skip
    _subtotals(rows, {c.id: c.parent_id for c in codes})
    total = budget_total([r.amount for r in rows if r.state == "ok" and r.amount is not None])
    return BudgetSheet(sheet=sheet, rows=rows, total=total, file_total=file_total)

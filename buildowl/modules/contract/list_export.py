"""Contract and claim lists as Excel, as the web list shows them (D-099).

Same filters as the list endpoints, then the view's visible columns, text filter and sort.
Without `core.amounts.read` money columns are left out (as on screen, D-076).
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Sequence
from typing import cast

from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import ServiceContext
from buildowl.core.i18n import translate
from buildowl.core.models import CostCode, Party
from buildowl.core.permissions import AMOUNTS_READ
from buildowl.core.xlsx import (
    MAX_ROWS,
    Column,
    ExportTooLarge,
    Kind,
    Row,
    apply_view,
    select_columns,
    write_table,
)
from buildowl.modules.contract import service, summary
from buildowl.modules.contract.schemas import ClaimFilter, ContractFilter

# column id (as in the web DataTable) -> (i18n key, kind)
CONTRACT_COLUMNS: dict[str, tuple[str, str]] = {
    "number": ("contract.field.number", "text"),
    "party": ("contract.field.party", "text"),
    "unit": ("contract.field.unit", "text"),
    "contract_date": ("contract.field.contract_date", "date"),
    "end_date": ("contract.field.end_date", "date"),
    "amount": ("contract.field.amount", "money"),
    "number_series": ("contract.field.document_no", "text"),
    "status": ("contract.field.status", "text"),
}
CLAIM_COLUMNS: dict[str, tuple[str, str]] = {
    "period_end": ("claim.field.period_end", "date"),
    "contract_number": ("contract.field.number", "text"),
    "party": ("contract.field.party", "text"),
    "claim_no": ("claim.field.claim_no", "text"),
    "number_series": ("contract.field.document_no", "text"),
    "gross": ("claim.field.gross", "money"),
    "total_deductions": ("claim.field.total_deductions", "money"),
    "payable": ("claim.field.payable", "money"),
    "status": ("contract.field.status", "text"),
}


def _columns(
    spec: dict[str, tuple[str, str]], wanted: Sequence[str], amounts: bool, locale: str
) -> list[Column]:
    available = [
        Column(key, translate(label, locale), cast(Kind, kind))
        for key, (label, kind) in spec.items()
    ]
    return select_columns(available, wanted, lambda c: amounts or c.kind != "money")


async def _write(
    title: str, cols: Sequence[Column], rows: Sequence[Row], text: str | None,
    sort: Sequence[tuple[str, bool]],
) -> bytes:  # fmt: skip
    """In a thread: a long list takes seconds and must not hold up everybody's requests."""
    return await asyncio.to_thread(
        lambda: write_table(title, cols, apply_view(rows, cols, text, sort))
    )


def _amounts(ctx: ServiceContext, project_id: uuid.UUID | None) -> bool:
    return ctx.can(AMOUNTS_READ, project_id)


async def contracts_xlsx(
    session: AsyncSession,
    ctx: ServiceContext,
    filters: ContractFilter,
    *,
    columns: Sequence[str] = (),
    text: str | None = None,
    sort: Sequence[tuple[str, bool]] = (),
    locale: str = "tr",
) -> bytes:
    found = await service.list_contracts(session, ctx, filters, limit=MAX_ROWS + 1)
    if len(found) > MAX_ROWS:
        raise ExportTooLarge(f"more than {MAX_ROWS} contracts")
    parties = await summary.names(session, Party, {c.party_id for c, _, _ in found})
    units = await summary.names(session, CostCode, {c.unit_id for c, _, _ in found if c.unit_id})
    amounts = _amounts(ctx, filters.project_id)
    rows: list[Row] = [
        {
            "number": c.number,
            "party": parties.get(c.party_id, ""),
            "unit": units.get(c.unit_id, "") if c.unit_id else None,
            "contract_date": c.contract_date,
            "end_date": c.end_date,
            "amount": c.amount if amounts else None,
            "number_series": d.number,
            "status": translate(f"status.{d.status}", locale),
        }
        for c, d, _ in found
    ]
    cols = _columns(CONTRACT_COLUMNS, columns, amounts, locale)
    return await _write(translate("contract.list.title", locale), cols, rows, text, sort)


async def claims_xlsx(
    session: AsyncSession,
    ctx: ServiceContext,
    filters: ClaimFilter,
    *,
    columns: Sequence[str] = (),
    text: str | None = None,
    sort: Sequence[tuple[str, bool]] = (),
    locale: str = "tr",
) -> bytes:
    found = await service.list_claims_page(session, ctx, filters, limit=MAX_ROWS + 1)
    if len(found) > MAX_ROWS:
        raise ExportTooLarge(f"more than {MAX_ROWS} claims")
    parties = await summary.names(session, Party, {k.party_id for _, _, _, k in found})
    amounts = _amounts(ctx, filters.project_id)
    rows: list[Row] = [
        {
            "period_end": c.period_end,
            "contract_number": k.number,
            "party": parties.get(k.party_id, ""),
            "claim_no": c.claim_no,
            "number_series": d.number,
            "gross": c.gross if amounts else None,
            "total_deductions": c.total_deductions if amounts else None,
            "payable": c.payable if amounts else None,
            "status": translate(f"status.{d.status}", locale),
        }
        for c, d, _, k in found
    ]
    cols = _columns(CLAIM_COLUMNS, columns, amounts, locale)
    return await _write(translate("claim.list.title", locale), cols, rows, text, sort)

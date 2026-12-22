"""Contract and claim lists as Excel, as the web list shows them (core/list_export.py)."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import ServiceContext
from buildowl.core.i18n import translate
from buildowl.core.list_export import FETCH, Spec, limited, list_xlsx, names
from buildowl.core.models import CostCode, Party
from buildowl.core.permissions import AMOUNTS_READ
from buildowl.core.xlsx import Row
from buildowl.modules.contract import service
from buildowl.modules.contract.schemas import ClaimFilter, ContractFilter

CONTRACT_COLUMNS: Spec = {
    "number": ("contract.field.number", "text"),
    "party": ("contract.field.party", "text"),
    "unit": ("contract.field.unit", "text"),
    "contract_date": ("contract.field.contract_date", "date"),
    "end_date": ("contract.field.end_date", "date"),
    "amount": ("contract.field.amount", "money"),
    "number_series": ("list.document_no", "text"),
    "status": ("list.status", "text"),
}
CLAIM_COLUMNS: Spec = {
    "period_end": ("claim.field.period_end", "date"),
    "contract_number": ("contract.field.number", "text"),
    "party": ("contract.field.party", "text"),
    "claim_no": ("claim.field.claim_no", "text"),
    "number_series": ("list.document_no", "text"),
    "gross": ("claim.field.gross", "money"),
    "total_deductions": ("claim.field.total_deductions", "money"),
    "payable": ("claim.field.payable", "money"),
    "status": ("list.status", "text"),
}


async def contracts_xlsx(
    session: AsyncSession, ctx: ServiceContext, filters: ContractFilter,
    *, columns: Sequence[str] | None = None,
) -> bytes:  # fmt: skip
    lang = filters.lang
    found = limited(await service.list_contracts(session, ctx, filters, limit=FETCH))
    parties = await names(session, Party, {c.party_id for c, _, _ in found})
    units = await names(session, CostCode, {c.unit_id for c, _, _ in found})
    rows: list[Row] = [
        {
            "number": c.number,
            "party": parties.get(c.party_id, ""),
            "unit": units.get(c.unit_id),
            "contract_date": c.contract_date,
            "end_date": c.end_date,
            "amount": c.amount,
            "number_series": d.number,
            "status": translate(f"status.{d.status}", lang),
        }
        for c, d, _ in found
    ]
    return await list_xlsx(
        "contract.list.title", CONTRACT_COLUMNS, rows, columns=columns, lang=lang,
        amounts=ctx.can(AMOUNTS_READ, filters.project_id),
    )  # fmt: skip


async def claims_xlsx(
    session: AsyncSession, ctx: ServiceContext, filters: ClaimFilter,
    *, columns: Sequence[str] | None = None,
) -> bytes:  # fmt: skip
    lang = filters.lang
    found = limited(await service.list_claims_page(session, ctx, filters, limit=FETCH))
    parties = await names(session, Party, {k.party_id for _, _, _, k in found})
    rows: list[Row] = [
        {
            "period_end": c.period_end,
            "contract_number": k.number,
            "party": parties.get(k.party_id, ""),
            "claim_no": c.claim_no,
            "number_series": d.number,
            "gross": c.gross,
            "total_deductions": c.total_deductions,
            "payable": c.payable,
            "status": translate(f"status.{d.status}", lang),
        }
        for c, d, _, k in found
    ]
    return await list_xlsx(
        "claim.list.title", CLAIM_COLUMNS, rows, columns=columns, lang=lang,
        amounts=ctx.can(AMOUNTS_READ, filters.project_id),
    )  # fmt: skip

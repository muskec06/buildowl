"""Assistant tool `contract.claim_explain`: why a claim has its amount (D-136).

The steps come from `calc.explain_claim` over the stored claim figures; nothing is
recomputed here. Amounts follow the caller's amount mask like the screens."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import explain_claim
from buildowl.core.context import ServiceContext
from buildowl.core.models import Party
from buildowl.core.permissions import AMOUNT, mask_amounts
from buildowl.modules.contract.schemas import ClaimFilter
from buildowl.modules.contract.service import (
    _result,
    claim_rates,
    get_claim_with_contract,
    list_claims_page,
)

Amount = Annotated[Decimal | None, AMOUNT]


class ClaimListQuery(BaseModel):
    project_id: uuid.UUID
    period_from: date | None = None
    period_to: date | None = None
    limit: int = Field(default=20, ge=1, le=100)


class ClaimItemOut(BaseModel):
    claim_id: uuid.UUID
    document_number: str | None
    status: str
    contract_number: str
    party: str
    period_end: date
    gross: Amount
    payable: Amount


class ClaimListOut(BaseModel):
    items: list[ClaimItemOut]  # latest change first


class ClaimExplainQuery(BaseModel):
    claim_id: uuid.UUID


class ExplainLineOut(BaseModel):
    key: str  # gross, retention, overhead, advance_offset, barter, stamp, other,
    # total_deductions, net, vat, withholding, payable
    sign: int  # +1 adds, -1 subtracts, 0 running total
    amount: Amount
    rate: Decimal | None  # set when the amount follows the contract's rate
    base: str | None  # "gross" | "vat"
    source: str  # "rate" | "entered" | "total"


class ClaimExplanationOut(BaseModel):
    claim_id: uuid.UUID
    document_number: str | None
    status: str
    contract_number: str
    party: str
    period_end: date
    lines: list[ExplainLineOut]


async def claim_explain(
    session: AsyncSession, ctx: ServiceContext, query: ClaimExplainQuery
) -> ClaimExplanationOut:
    claim, doc, contract = await get_claim_with_contract(session, ctx, query.claim_id)
    steps = explain_claim(_result(claim), await claim_rates(session, contract))
    party = await session.get(Party, contract.party_id)
    lines = [
        mask_amounts(
            ExplainLineOut(key=s.key, sign=s.sign, amount=s.amount, rate=s.rate, base=s.base,
                           source=s.source),
            ctx, contract.project_id,
        )
        for s in steps
    ]  # fmt: skip
    return ClaimExplanationOut(
        claim_id=claim.id,
        document_number=doc.number,
        status=str(doc.status),
        contract_number=contract.number,
        party=party.name if party is not None else "",
        period_end=claim.period_end,
        lines=lines,
    )


async def claims(session: AsyncSession, ctx: ServiceContext, query: ClaimListQuery) -> ClaimListOut:
    """Claims of a project (to find the one to explain)."""
    filters = ClaimFilter(project_id=query.project_id, period_from=query.period_from,
                          period_to=query.period_to)  # fmt: skip
    rows = await list_claims_page(session, ctx, filters, limit=query.limit)
    parties = {c.party_id for _, _, _, c in rows}
    names = {p.id: p.name for p in [await session.get(Party, pid) for pid in parties] if p}
    return ClaimListOut(
        items=[
            mask_amounts(
                ClaimItemOut(claim_id=claim.id, document_number=doc.number, status=str(doc.status),
                             contract_number=contract.number,
                             party=names.get(contract.party_id, ""), period_end=claim.period_end,
                             gross=claim.gross, payable=claim.payable),
                ctx, query.project_id,
            )
            for claim, doc, _, contract in rows
        ]
    )  # fmt: skip

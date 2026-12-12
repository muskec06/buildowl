"""Project-level contract reporting (PROJECT.md section 6): totals by unit/party/contract,
monthly claim flow and warnings. Each function is also an assistant tool (manifest):
`(session, ctx, query) -> output`, with the caller's permissions and amount masking."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import (
    ContractSummary,
    DurationStatus,
    SummaryTotals,
    contract_warnings,
    summarize_contract,
    total_summaries,
)
from buildowl.core.context import ServiceContext, require
from buildowl.core.db import utcnow
from buildowl.core.models import CostCode, Document, Org, Party
from buildowl.core.permissions import AMOUNT, mask_amounts
from buildowl.modules.contract.models import Claim, Contract
from buildowl.modules.contract.service import (
    CLAIM_DOC,
    CONTRACT_DOC,
    _result,
    _terms,
    extra_orders,
    payments_by_contract,
)

Basis = Literal["approved", "submitted", "all"]
BASIS_STATUSES: dict[str, tuple[str, ...]] = {
    "approved": ("approved",),
    "submitted": ("approved", "pending"),
    "all": ("draft", "pending", "approved"),
}
Amount = Annotated[Decimal | None, AMOUNT]
OVERDUE = "duration_overdue"


# --- inputs ----------------------------------------------------------------------------


class SummaryQuery(BaseModel):
    """`basis`: which documents count — approved (default), approved + pending, or all
    except cancelled (D-083)."""

    project_id: uuid.UUID
    basis: Basis = "approved"
    group_by: Literal["unit", "party", "contract"] = "unit"
    today: date | None = None


class MonthlyQuery(BaseModel):
    project_id: uuid.UUID
    basis: Basis = "approved"
    period_from: date | None = None
    period_to: date | None = None


class WarningsQuery(BaseModel):
    project_id: uuid.UUID
    basis: Basis = "approved"
    today: date | None = None


# --- outputs ---------------------------------------------------------------------------


class TotalsOut(BaseModel):
    contracts: int
    overdue: int
    completion: Decimal
    current_amount: Amount
    total_gross: Amount
    remaining: Amount
    total_retention: Amount
    total_overhead: Amount
    total_stamp: Amount
    total_other: Amount
    other_deductions: Amount
    advance_paid: Amount
    advance_offset: Amount
    remaining_advance: Amount
    barter_deducted: Amount
    remaining_barter: Amount
    total_payable: Amount
    claim_payments: Amount
    remaining_debt: Amount


class GroupOut(TotalsOut):
    key: uuid.UUID | None  # unit / party / contract id; None = no unit
    label: str


class ProjectSummaryOut(BaseModel):
    project_id: uuid.UUID
    basis: Basis
    today: date
    group_by: str
    totals: TotalsOut
    groups: list[GroupOut]


class MonthOut(BaseModel):
    month: str  # YYYY-MM
    claims: int
    gross: Amount
    total_deductions: Amount
    vat: Amount
    payable: Amount


class MonthlyFlowOut(BaseModel):
    project_id: uuid.UUID
    basis: Basis
    months: list[MonthOut]


class ContractWarningOut(BaseModel):
    contract_id: uuid.UUID
    number: str
    party: str
    codes: list[str]


class WarningsOut(BaseModel):
    project_id: uuid.UUID
    basis: Basis
    today: date
    contracts: list[ContractWarningOut]


# --- data ------------------------------------------------------------------------------


async def resolve_today(session: AsyncSession, ctx: ServiceContext, given: date | None) -> date:
    if given is not None:
        return given
    org = await session.get(Org, ctx.org_id)
    return utcnow().astimezone(ZoneInfo(org.timezone if org else "Europe/Istanbul")).date()


async def load_project(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID, basis: Basis, today: date
) -> list[tuple[Contract, list[Claim], ContractSummary]]:
    """Contracts of the basis with their claims (by period) and calc summaries."""
    require(ctx, "contract.read", project_id)
    statuses = BASIS_STATUSES[basis]
    contracts = list(
        await session.scalars(
            select(Contract)
            .join(
                Document, (Document.entity_id == Contract.id) & (Document.doc_type == CONTRACT_DOC)
            )
            .where(
                Contract.org_id == ctx.org_id,
                Contract.project_id == project_id,
                Document.status.in_(statuses),
            )
            .order_by(Contract.number)
        )
    )
    claims: defaultdict[uuid.UUID, list[Claim]] = defaultdict(list)
    for claim in await session.scalars(
        select(Claim)
        .join(Document, (Document.entity_id == Claim.id) & (Document.doc_type == CLAIM_DOC))
        .where(Claim.project_id == project_id, Document.status.in_(statuses))
        .order_by(Claim.period_end, Claim.claim_no)
    ):
        claims[claim.contract_id].append(claim)
    payments = await payments_by_contract(session, ctx, [c.id for c in contracts], statuses)
    extras = await extra_orders(session, [c.id for c in contracts], statuses)
    return [
        (
            c,
            claims[c.id],
            summarize_contract(
                _terms(c, extras[c.id]), [_result(x) for x in claims[c.id]], payments[c.id], today
            ),
        )
        for c in contracts
    ]


async def _contracts(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID, basis: Basis, today: date
) -> list[tuple[Contract, ContractSummary]]:
    rows = await load_project(session, ctx, project_id, basis, today)
    return [(c, s) for c, _, s in rows]


def _totals(ctx: ServiceContext, totals: SummaryTotals, project_id: uuid.UUID) -> TotalsOut:
    out = TotalsOut(**{f: getattr(totals, f) for f in TotalsOut.model_fields})
    return mask_amounts(out, ctx, project_id)


async def names(
    session: AsyncSession, model: type[Party] | type[CostCode], ids: set[uuid.UUID]
) -> dict[uuid.UUID, str]:
    if not ids:
        return {}
    rows = await session.execute(select(model.id, model.name).where(model.id.in_(ids)))
    return {i: n for i, n in rows}


# --- tools -----------------------------------------------------------------------------


async def project_summary(
    session: AsyncSession, ctx: ServiceContext, query: SummaryQuery
) -> ProjectSummaryOut:
    today = await resolve_today(session, ctx, query.today)
    rows = await _contracts(session, ctx, query.project_id, query.basis, today)
    groups: defaultdict[uuid.UUID | None, list[ContractSummary]] = defaultdict(list)
    labels: dict[uuid.UUID | None, str] = {}
    for contract, summary in rows:
        key = {"unit": contract.unit_id, "party": contract.party_id, "contract": contract.id}[
            query.group_by
        ]
        groups[key].append(summary)
        if query.group_by == "contract":
            labels[key] = contract.number
    keys = {k for k in groups if k is not None}
    if query.group_by == "unit":
        labels |= await names(session, CostCode, keys)
    elif query.group_by == "party":
        labels |= await names(session, Party, keys)
    out_groups = [
        GroupOut(
            key=k,
            label=labels.get(k, ""),
            **_totals(ctx, total_summaries(v), query.project_id).model_dump(),
        )
        for k, v in groups.items()
    ]
    out_groups.sort(key=lambda g: g.label)
    return ProjectSummaryOut(
        project_id=query.project_id, basis=query.basis, today=today, group_by=query.group_by,
        totals=_totals(ctx, total_summaries([s for _, s in rows]), query.project_id),
        groups=out_groups,
    )  # fmt: skip


async def monthly_flow(
    session: AsyncSession, ctx: ServiceContext, query: MonthlyQuery
) -> MonthlyFlowOut:
    require(ctx, "contract.read", query.project_id)
    stmt = (
        select(Claim)
        .join(Document, (Document.entity_id == Claim.id) & (Document.doc_type == CLAIM_DOC))
        .where(
            Claim.org_id == ctx.org_id,
            Claim.project_id == query.project_id,
            Document.status.in_(BASIS_STATUSES[query.basis]),
        )
    )
    if query.period_from is not None:
        stmt = stmt.where(Claim.period_end >= query.period_from)
    if query.period_to is not None:
        stmt = stmt.where(Claim.period_end <= query.period_to)
    months: defaultdict[str, list[Claim]] = defaultdict(list)
    for claim in await session.scalars(stmt):
        months[claim.period_end.strftime("%Y-%m")].append(claim)
    zero = Decimal("0.00")
    out = [
        mask_amounts(
            MonthOut(
                month=m,
                claims=len(cs),
                gross=sum((c.gross for c in cs), zero),
                total_deductions=sum((c.total_deductions for c in cs), zero),
                vat=sum((c.vat for c in cs), zero),
                payable=sum((c.payable for c in cs), zero),
            ),
            ctx,
            query.project_id,
        )
        for m, cs in sorted(months.items())
    ]
    return MonthlyFlowOut(project_id=query.project_id, basis=query.basis, months=out)


async def warnings(session: AsyncSession, ctx: ServiceContext, query: WarningsQuery) -> WarningsOut:
    """Contracts with at least one warning (calc codes, then `duration_overdue`)."""
    today = await resolve_today(session, ctx, query.today)
    rows = await _contracts(session, ctx, query.project_id, query.basis, today)
    parties = await names(session, Party, {c.party_id for c, _ in rows})
    extras = await extra_orders(session, [c.id for c, _ in rows], BASIS_STATUSES[query.basis])
    found: list[ContractWarningOut] = []
    for contract, summary in rows:
        terms = _terms(contract, extras[contract.id])
        codes = [str(w) for w in contract_warnings(terms, summary)]
        if summary.duration_status is DurationStatus.OVERDUE:
            codes.append(OVERDUE)
        if codes:
            found.append(
                ContractWarningOut(
                    contract_id=contract.id,
                    number=contract.number,
                    party=parties.get(contract.party_id, ""),
                    codes=codes,
                )
            )
    return WarningsOut(project_id=query.project_id, basis=query.basis, today=today, contracts=found)

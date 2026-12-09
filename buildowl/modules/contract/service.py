"""contract service: other modules call only this; permission checks here.

Every amount is produced by buildowl.calc; this layer only loads inputs and stores results.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import (
    ClaimOverrides,
    ClaimRates,
    ClaimResult,
    ContractTerms,
    Payment,
    advance_rate,
    calculate_claim,
    contract_warnings,
    summarize_contract,
)
from buildowl.core import documents
from buildowl.core.context import NotFound, ServiceContext, check_org, require
from buildowl.core.events import Event, bus
from buildowl.core.models import CostCode, Document, Party, Project
from buildowl.core.modules import enabled_modules
from buildowl.core.parameters import get_decimal_parameters
from buildowl.core.permissions import mask_amounts
from buildowl.modules.contract import events
from buildowl.modules.contract.models import Claim, Contract
from buildowl.modules.contract.schemas import ClaimCreate, ContractCreate, ContractSummaryOut

RATE_KEYS = ("retention", "overhead", "vat", "withholding", "stamp")
CONTRACT_DOC = "contract.contract"
CLAIM_DOC = "contract.claim"


async def _get_contract(
    session: AsyncSession, ctx: ServiceContext, contract_id: uuid.UUID, permission: str
) -> Contract:
    contract = await session.get(Contract, contract_id)
    if contract is None:
        raise NotFound("contract not found")
    check_org(ctx, contract.org_id)
    require(ctx, permission, contract.project_id)
    return contract


async def _publish(
    session: AsyncSession, ctx: ServiceContext, name: str, project_id: uuid.UUID, **payload: str
) -> None:
    event = Event(name, ctx.org_id, payload, project_id=project_id, actor_id=ctx.user_id)
    await bus.publish(event, session, await enabled_modules(session, ctx.org_id))


async def claim_rates(session: AsyncSession, contract: Contract) -> ClaimRates:
    """Contract override → project parameter → org parameter → calc default."""
    params = await get_decimal_parameters(session, contract.org_id, contract.project_id, "rate.")
    defaults = ClaimRates()
    values: dict[str, Decimal] = {}
    for key in RATE_KEYS:
        own: Decimal | None = getattr(contract, f"{key}_rate")
        default: Decimal = getattr(defaults, key)
        fallback = params.get(f"rate.{key}", default)
        values[key] = fallback if own is None else own
    return ClaimRates(advance=advance_rate(contract.advance, contract.amount), **values)


def _terms(contract: Contract) -> ContractTerms:
    return ContractTerms(
        amount=contract.amount,
        extra_work=contract.extra_work,
        advance=contract.advance,
        barter_amount=contract.barter_amount,
        end_date=contract.end_date,
    )


def _result(claim: Claim) -> ClaimResult:
    return ClaimResult(
        gross=claim.gross,
        retention=claim.retention,
        overhead=claim.overhead,
        advance_offset=claim.advance_offset,
        barter=claim.barter,
        stamp=claim.stamp,
        other=claim.other,
        total_deductions=claim.total_deductions,
        net=claim.net,
        vat=claim.vat,
        withholding=claim.withholding,
        payable=claim.payable,
    )


async def create_contract(
    session: AsyncSession, ctx: ServiceContext, data: ContractCreate
) -> Contract:
    require(ctx, "contract.write", data.project_id)
    project = await session.get(Project, data.project_id)
    party = await session.get(Party, data.party_id)
    unit = await session.get(CostCode, data.unit_id) if data.unit_id else None
    for record in (project, party, unit):
        if record is not None:
            check_org(ctx, record.org_id)
    if project is None or party is None or (data.unit_id and unit is None):
        raise NotFound("project, party or unit not found")
    contract = Contract(org_id=ctx.org_id, **data.model_dump())
    with ctx.acting():
        session.add(contract)
        await session.flush()
        await documents.create_document(
            session, ctx, CONTRACT_DOC, contract.id, contract.project_id
        )
        await _publish(
            session,
            ctx,
            events.CONTRACT_CREATED,
            contract.project_id,
            contract_id=str(contract.id),
        )
    return contract


async def record_claim(
    session: AsyncSession, ctx: ServiceContext, contract_id: uuid.UUID, data: ClaimCreate
) -> Claim:
    contract = await _get_contract(session, ctx, contract_id, "contract.claim.write")
    overrides = ClaimOverrides(
        retention=data.retention_manual,
        overhead=data.overhead_manual,
        advance_offset=data.advance_offset_manual,
        stamp=data.stamp_manual,
        vat=data.vat_manual,
        withholding=data.withholding_manual,
    )
    result = calculate_claim(
        data.gross,
        await claim_rates(session, contract),
        barter=data.barter,
        other=data.other,
        overrides=overrides,
    )
    claim = Claim(
        org_id=ctx.org_id,
        project_id=contract.project_id,
        contract_id=contract.id,
        period_end=data.period_end,
        claim_no=data.claim_no,
        other_note=data.other_note,
        note=data.note,
        retention_manual=data.retention_manual,
        overhead_manual=data.overhead_manual,
        advance_offset_manual=data.advance_offset_manual,
        stamp_manual=data.stamp_manual,
        vat_manual=data.vat_manual,
        withholding_manual=data.withholding_manual,
        gross=result.gross,
        barter=result.barter,
        other=result.other,
        retention=result.retention,
        overhead=result.overhead,
        advance_offset=result.advance_offset,
        stamp=result.stamp,
        total_deductions=result.total_deductions,
        net=result.net,
        vat=result.vat,
        withholding=result.withholding,
        payable=result.payable,
    )
    with ctx.acting():
        session.add(claim)
        await session.flush()
        await documents.create_document(session, ctx, CLAIM_DOC, claim.id, claim.project_id)
        await _publish(
            session,
            ctx,
            events.CLAIM_RECORDED,
            contract.project_id,
            contract_id=str(contract.id),
            claim_id=str(claim.id),
            period_end=claim.period_end.isoformat(),
            gross=str(claim.gross),
            payable=str(claim.payable),
        )
    return claim


async def submit_contract(
    session: AsyncSession, ctx: ServiceContext, contract_id: uuid.UUID
) -> Document:
    """Send a contract for approval; approval limits use the contract amount (VAT excluded)."""
    contract = await _get_contract(session, ctx, contract_id, "contract.write")
    doc = await documents.get_document(session, ctx, CONTRACT_DOC, contract.id)
    return await documents.submit(session, ctx, doc, amount=contract.amount)


async def submit_claim(session: AsyncSession, ctx: ServiceContext, claim_id: uuid.UUID) -> Document:
    """Send a claim for approval; approval limits use the gross claim amount (calc, D-066)."""
    claim = await session.get(Claim, claim_id)
    if claim is None:
        raise NotFound("claim not found")
    check_org(ctx, claim.org_id)
    doc = await documents.get_document(session, ctx, CLAIM_DOC, claim.id)
    return await documents.submit(session, ctx, doc, amount=claim.gross)


async def list_claims(
    session: AsyncSession, ctx: ServiceContext, contract_id: uuid.UUID
) -> list[Claim]:
    await _get_contract(session, ctx, contract_id, "contract.read")
    rows = await session.scalars(
        select(Claim)
        .where(Claim.contract_id == contract_id, Claim.org_id == ctx.org_id)
        .order_by(Claim.period_end, Claim.created_at)
    )
    return list(rows)


async def contract_summary(
    session: AsyncSession,
    ctx: ServiceContext,
    contract_id: uuid.UUID,
    today: date,
    payments: Sequence[Payment] = (),
) -> ContractSummaryOut:
    """Summary via calc. Payments come from finance (Faz 5); until then the caller passes them."""
    contract = await _get_contract(session, ctx, contract_id, "contract.read")
    claims = [_result(c) for c in await list_claims(session, ctx, contract_id)]
    terms = _terms(contract)
    summary = summarize_contract(terms, claims, payments, today)
    out = ContractSummaryOut(
        contract_id=contract.id,
        warnings=contract_warnings(terms, summary),
        **{f: getattr(summary, f) for f in summary.__dataclass_fields__},
    )
    return mask_amounts(out, ctx, contract.project_id)

"""One-line summaries of contract documents for the approval inbox (DocumentType.describe)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from buildowl.core.context import ServiceContext
from buildowl.core.models import Party
from buildowl.core.registry import DocumentSummary
from buildowl.modules.contract.models import (
    Claim,
    Contract,
    ExtraWork,
    FinalAccount,
    RetentionRelease,
)

Summaries = dict[uuid.UUID, DocumentSummary]


async def contract(
    session: AsyncSession, ctx: ServiceContext, ids: Sequence[uuid.UUID]
) -> Summaries:
    query = (
        select(Contract.id, Contract.number, Party.name, Contract.contract_date)
        .join(Party, Party.id == Contract.party_id)
        .where(Contract.org_id == ctx.org_id, Contract.id.in_(ids))
    )
    return {
        i: DocumentSummary(subject, party, day)
        for i, subject, party, day in await session.execute(query)
    }


async def _of_contract(
    session: AsyncSession, ctx: ServiceContext, ids: Sequence[uuid.UUID], model: Any,
    day: InstrumentedAttribute[date],
) -> Summaries:  # fmt: skip
    query = (
        select(model.id, Contract.number, Party.name, day)
        .join(Contract, Contract.id == model.contract_id)
        .join(Party, Party.id == Contract.party_id)
        .where(model.org_id == ctx.org_id, model.id.in_(ids))
    )
    return {
        i: DocumentSummary(subject, party, day)
        for i, subject, party, day in await session.execute(query)
    }


async def claim(session: AsyncSession, ctx: ServiceContext, ids: Sequence[uuid.UUID]) -> Summaries:
    return await _of_contract(session, ctx, ids, Claim, Claim.period_end)


async def extra_work(
    session: AsyncSession, ctx: ServiceContext, ids: Sequence[uuid.UUID]
) -> Summaries:
    return await _of_contract(session, ctx, ids, ExtraWork, ExtraWork.order_date)


async def retention_release(
    session: AsyncSession, ctx: ServiceContext, ids: Sequence[uuid.UUID]
) -> Summaries:
    return await _of_contract(session, ctx, ids, RetentionRelease, RetentionRelease.release_date)


async def final_account(
    session: AsyncSession, ctx: ServiceContext, ids: Sequence[uuid.UUID]
) -> Summaries:
    return await _of_contract(session, ctx, ids, FinalAccount, FinalAccount.account_date)

"""One-line summaries of cost documents for the approval inbox (DocumentType.describe)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import ServiceContext
from buildowl.core.models import Party
from buildowl.core.registry import DocumentSummary
from buildowl.modules.cost.models import Budget, Expense

Summaries = dict[uuid.UUID, DocumentSummary]


async def budget(session: AsyncSession, ctx: ServiceContext, ids: Sequence[uuid.UUID]) -> Summaries:
    query = select(Budget.id, Budget.description).where(
        Budget.org_id == ctx.org_id, Budget.id.in_(ids)
    )
    return {i: DocumentSummary(subject) for i, subject in await session.execute(query)}


async def expense(
    session: AsyncSession, ctx: ServiceContext, ids: Sequence[uuid.UUID]
) -> Summaries:
    query = (
        select(Expense.id, Expense.description, Party.name, Expense.expense_date)
        .outerjoin(Party, Party.id == Expense.party_id)
        .where(Expense.org_id == ctx.org_id, Expense.id.in_(ids))
    )
    return {
        i: DocumentSummary(subject, party, day)
        for i, subject, party, day in await session.execute(query)
    }

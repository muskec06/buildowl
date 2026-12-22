"""One-line summaries of procurement documents for the approval inbox (DocumentType.describe)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import ServiceContext
from buildowl.core.models import Party
from buildowl.core.registry import DocumentSummary
from buildowl.modules.procurement.models import Order, Request

Summaries = dict[uuid.UUID, DocumentSummary]


async def request(
    session: AsyncSession, ctx: ServiceContext, ids: Sequence[uuid.UUID]
) -> Summaries:
    query = select(Request.id, Request.description, Request.request_date).where(
        Request.org_id == ctx.org_id, Request.id.in_(ids)
    )
    return {
        i: DocumentSummary(subject, None, day) for i, subject, day in await session.execute(query)
    }


async def order(session: AsyncSession, ctx: ServiceContext, ids: Sequence[uuid.UUID]) -> Summaries:
    query = (
        select(Order.id, Order.note, Party.name, Order.order_date)
        .join(Party, Party.id == Order.party_id)
        .where(Order.org_id == ctx.org_id, Order.id.in_(ids))
    )
    return {
        i: DocumentSummary(subject, party, day)
        for i, subject, party, day in await session.execute(query)
    }

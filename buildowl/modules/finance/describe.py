"""One-line summaries of finance documents for the approval inbox (DocumentType.describe)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import ServiceContext
from buildowl.core.models import Party
from buildowl.core.registry import DocumentSummary
from buildowl.modules.finance.models import Payment

Summaries = dict[uuid.UUID, DocumentSummary]


async def payment(
    session: AsyncSession, ctx: ServiceContext, ids: Sequence[uuid.UUID]
) -> Summaries:
    query = (
        select(Payment.id, Payment.description, Party.name, Payment.payment_date)
        .join(Party, Party.id == Payment.party_id)
        .where(Payment.org_id == ctx.org_id, Payment.id.in_(ids))
    )
    return {
        i: DocumentSummary(subject, party, day)
        for i, subject, party, day in await session.execute(query)
    }

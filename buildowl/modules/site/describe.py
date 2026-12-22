"""One-line summaries of site documents for the approval inbox (DocumentType.describe)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import ServiceContext
from buildowl.core.registry import DocumentSummary
from buildowl.modules.site.models import DailyReport

Summaries = dict[uuid.UUID, DocumentSummary]


async def daily_report(
    session: AsyncSession, ctx: ServiceContext, ids: Sequence[uuid.UUID]
) -> Summaries:
    query = select(DailyReport.id, DailyReport.report_date).where(
        DailyReport.org_id == ctx.org_id, DailyReport.id.in_(ids)
    )
    return {i: DocumentSummary(date=day) for i, day in await session.execute(query)}

"""Provider `core.search`: firms by name or tax number."""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import ServiceContext
from buildowl.core.models import Party
from buildowl.core.search import LIMIT, Hit, matches
from buildowl.modules.supplier.service import READ


async def search(session: AsyncSession, ctx: ServiceContext, *, needle: str) -> list[Hit]:
    if not ctx.can(READ):  # company cards belong to the whole organization, like the list
        return []
    rows = await session.scalars(
        select(Party)
        .where(Party.org_id == ctx.org_id,
               or_(matches(Party.name, needle), matches(Party.tax_no, needle)))
        .order_by(func.length(Party.name), Party.name, Party.id)
        .limit(LIMIT)
    )  # fmt: skip
    return [Hit("supplier.search.firm", p.name, p.tax_no or "", f"/supplier/{p.id}") for p in rows]

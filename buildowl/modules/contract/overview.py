"""Providers `core.search` and `core.project_overview`: contracts found by number or firm, and
the contract figures of a project (approved documents, as on the summary screen)."""

from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import DurationStatus, contract_warnings, total_summaries
from buildowl.core import documents
from buildowl.core.context import ServiceContext
from buildowl.core.models import Document, Party
from buildowl.core.orgtime import local_today
from buildowl.core.overview import Metric, money
from buildowl.core.search import LIMIT, Hit, matches, readable
from buildowl.modules.contract.models import Contract
from buildowl.modules.contract.service import CONTRACT_DOC, _terms, extra_orders
from buildowl.modules.contract.summary import BASIS_STATUSES, load_project

READ = "contract.read"


async def search(session: AsyncSession, ctx: ServiceContext, *, needle: str) -> list[Hit]:
    rows = await session.execute(
        select(Contract, Party.name)
        .join(Party, Party.id == Contract.party_id)
        .join(Document, (Document.entity_id == Contract.id) & (Document.doc_type == CONTRACT_DOC))
        .where(
            Contract.org_id == ctx.org_id, readable(ctx, READ, Contract.project_id),
            Document.status != documents.Status.CANCELLED,
            or_(matches(Contract.number, needle), matches(Party.name, needle)),
        )
        .order_by(matches(Contract.number, needle).desc(), func.length(Contract.number),
                  Contract.number, Contract.id)
        .limit(LIMIT)
    )  # fmt: skip
    return [
        Hit("contract.doc.contract", c.number, firm, f"/contract/{c.id}", c.project_id)
        for c, firm in rows.all()
    ]


async def overview(
    session: AsyncSession, ctx: ServiceContext, *, project_id: uuid.UUID
) -> list[Metric]:
    if not ctx.can(READ, project_id):
        return []
    today = await local_today(session, ctx.org_id)
    rows = await load_project(session, ctx, project_id, "approved", today)
    extras = await extra_orders(session, [c.id for c, _, _ in rows], BASIS_STATUSES["approved"])
    total = total_summaries([s for _, _, s in rows])
    warned = sum(
        1 for c, _, s in rows
        if s.duration_status is DurationStatus.OVERDUE
        or contract_warnings(_terms(c, extras[c.id]), s)
    )  # fmt: skip
    return [
        money(ctx, project_id, "contract.overview.amount", total.current_amount),
        money(ctx, project_id, "contract.overview.claimed", total.total_gross),
        money(ctx, project_id, "contract.overview.debt", total.remaining_debt),
        Metric("contract.overview.warnings", "count", warned, warned > 0),
    ]

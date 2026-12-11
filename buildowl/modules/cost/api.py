"""cost HTTP endpoints under /api/v1/cost/ (mounted from the manifest).

Approve / return / cancel / comments / history of budgets are the shared /api/v1/documents
endpoints."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.api.common import IdempotencyDep
from buildowl.core.api.deps import ContextDep, SessionDep
from buildowl.core.api.documents import DocumentOut, document_out
from buildowl.core.context import ServiceContext
from buildowl.core.models import Document
from buildowl.modules.cost import service
from buildowl.modules.cost.models import Budget
from buildowl.modules.cost.schemas import (
    BudgetCreate,
    BudgetDetailOut,
    BudgetFilter,
    BudgetLineOut,
    BudgetOut,
    BudgetUpdate,
    RolledUpOut,
)

router = APIRouter(prefix="/api/v1/cost", tags=["cost"])


def _budget_out(b: Budget, doc: Document, total: Decimal) -> BudgetOut:
    return BudgetOut(
        id=b.id,
        project_id=b.project_id,
        revision_of=b.revision_of,
        description=b.description,
        document_id=doc.id,
        number_series=doc.number,
        status=doc.status,
        total=total,
        changed_at=max(b.updated_at, doc.updated_at),
    )


async def _detail(
    session: AsyncSession, ctx: ServiceContext, st: service.BudgetState
) -> BudgetDetailOut:
    own = {line.cost_code_id: line.amount for line in st.lines}
    return BudgetDetailOut(
        budget=_budget_out(st.budget, st.document, st.total),
        document=await document_out(session, ctx, st.document),
        lines=[BudgetLineOut.model_validate(x, from_attributes=True) for x in st.lines],
        rollup=[
            RolledUpOut(cost_code_id=code, own=own.get(code, Decimal("0.00")), total=total)
            for code, total in st.rollup.items()
        ],
    )


@router.get("/budgets")
async def list_budgets(
    session: SessionDep, ctx: ContextDep, filters: Annotated[BudgetFilter, Query()]
) -> list[BudgetOut]:
    return [_budget_out(b, d, t) for b, d, t in await service.list_budgets(session, ctx, filters)]


@router.post("/budgets", status_code=status.HTTP_201_CREATED)
async def create_budget(
    data: BudgetCreate, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> BudgetDetailOut:
    budget = await service.create_budget(session, ctx, data)
    st = await service.get_budget(session, ctx, budget.id)
    return await idem.remember(201, await _detail(session, ctx, st))


@router.get("/budget")
async def current_budget(
    project_id: uuid.UUID, session: SessionDep, ctx: ContextDep
) -> BudgetDetailOut | None:
    """The project's current (last approved) budget; null when none is approved yet."""
    st = await service.current_budget(session, ctx, project_id)
    return await _detail(session, ctx, st) if st else None


@router.get("/budgets/{budget_id}")
async def get_budget(budget_id: uuid.UUID, session: SessionDep, ctx: ContextDep) -> BudgetDetailOut:
    return await _detail(session, ctx, await service.get_budget(session, ctx, budget_id))


@router.patch("/budgets/{budget_id}")
async def update_budget(
    budget_id: uuid.UUID, data: BudgetUpdate, session: SessionDep, ctx: ContextDep,
    idem: IdempotencyDep,
) -> BudgetDetailOut:  # fmt: skip
    await service.update_budget(session, ctx, budget_id, data)
    st = await service.get_budget(session, ctx, budget_id)
    return await idem.remember(200, await _detail(session, ctx, st))


@router.post("/budgets/{budget_id}/submit")
async def submit_budget(
    budget_id: uuid.UUID, session: SessionDep, ctx: ContextDep, idem: IdempotencyDep
) -> DocumentOut:
    doc = await service.submit_budget(session, ctx, budget_id)
    return await idem.remember(200, await document_out(session, ctx, doc))

"""cost + finance together: a payment settles an approved expense, and an expense that live
payments settle cannot be cancelled."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import documents
from buildowl.core.context import ServiceContext
from buildowl.core.models import CostCode
from buildowl.modules.cost import service as cost
from buildowl.modules.cost.schemas import ExpenseCreate
from buildowl.modules.finance import service as finance
from buildowl.modules.finance.service import InvalidTarget, TargetHasPayments
from tests.integration.conftest import ALL, approve, payment_input

pytestmark = pytest.mark.db
D = Decimal
COST = frozenset({"cost.read", "cost.expense.write", "cost.expense.approve"})


async def _expense(
    session: AsyncSession, env: dict[str, Any], ctx: ServiceContext, *, party: bool = True
) -> uuid.UUID:
    code = await session.scalar(select(CostCode.id).where(CostCode.org_id == env["org"].id))
    data = ExpenseCreate.model_validate({
        "project_id": env["project"].id, "party_id": env["party"].id if party else None,
        "expense_date": "2026-12-10", "cost_code_id": code, "description": "Örnek harç",
        "net": "1000.05", "vat_rate": "0.20", "reference": "F-1",
    })  # fmt: skip
    return (await cost.create_expense(session, ctx, data)).id


def _ctx(env: dict[str, Any]) -> ServiceContext:
    return ServiceContext(org_id=env["org"].id, user_id=uuid.uuid4(), org_permissions=ALL | COST)


async def test_expense_payment(session: AsyncSession, env: dict[str, Any]) -> None:
    clerk, manager = _ctx(env), _ctx(env)
    expense_id = await _expense(session, env, clerk)
    draft = payment_input(env, "600.00", ("expense", expense_id, "600.00"))
    with pytest.raises(InvalidTarget):  # not approved yet: nothing to pay
        await finance.create_payment(session, clerk, draft)

    doc = await cost.submit_expense(session, clerk, expense_id)
    assert doc.amount == D("1200.06") and doc.number and doc.number.startswith("GDR-")
    await documents.approve(session, manager, doc)
    open_ = await finance.open_targets(session, clerk, env["project"].id, env["party"].id)
    [target] = [t for t, _, _ in open_ if t.kind == "expense"]
    assert (target.due, target.contract_id, target.expense_no) == (D("1200.06"), None, doc.number)

    payment = await finance.create_payment(session, clerk, draft)
    await approve(session, clerk, payment.id)
    after = await finance.open_targets(session, clerk, env["project"].id, env["party"].id)
    assert [(a, o) for t, a, o in after if t.kind == "expense"] == [(D("600.00"), D("600.06"))]

    with pytest.raises(TargetHasPayments):
        async with session.begin_nested():
            await documents.cancel(session, manager, doc, "vazgeçildi")


async def test_expense_without_firm_is_not_payable(
    session: AsyncSession, env: dict[str, Any]
) -> None:
    clerk = _ctx(env)
    expense_id = await _expense(session, env, clerk, party=False)
    doc = await documents.get_document(session, clerk, cost.EXPENSE_DOC, expense_id)
    await documents.import_approved(session, clerk, doc, "test")
    with pytest.raises(InvalidTarget):
        await finance.create_payment(
            session, clerk, payment_input(env, "10.00", ("expense", expense_id, "10.00"))
        )
    # no payment: cancelling is free
    await documents.cancel(session, clerk, doc, "vazgeçildi")
    assert doc.status == "cancelled"

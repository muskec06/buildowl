"""cost + contract + procurement + finance: the project cost summary against figures worked
out by hand (PROJECT.md section 6)."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc.cost import CostFigures
from buildowl.core import documents
from buildowl.core.context import ServiceContext
from buildowl.core.models import CostCode
from buildowl.modules.contract import service as contract
from buildowl.modules.contract.schemas import ClaimCreate, ContractCreate
from buildowl.modules.cost import service as cost
from buildowl.modules.cost.schemas import BudgetCreate, ExpenseCreate
from buildowl.modules.finance import service as finance
from buildowl.modules.procurement import service as procurement
from buildowl.modules.procurement.schemas import DeliveryCreate, OrderCreate
from tests.integration.conftest import ALL, approve, payment_input

pytestmark = pytest.mark.db
D = Decimal
PERMS = ALL | {
    "cost.read", "cost.budget.write", "cost.expense.write", "procurement.read",
    "procurement.order.write", "procurement.order.approve", "procurement.delivery.write",
    "cost.budget.approve", "cost.expense.approve",
}  # fmt: skip


async def _import(session: AsyncSession, ctx: ServiceContext, code: str, eid: uuid.UUID) -> None:
    doc = await documents.get_document(session, ctx, code, eid)
    await documents.import_approved(session, ctx, doc, "test")


async def test_project_cost(session: AsyncSession, env: dict[str, Any]) -> None:
    ctx = ServiceContext(org_id=env["org"].id, user_id=uuid.uuid4(), org_permissions=PERMS)
    org, project, party = env["org"].id, env["project"].id, env["party"].id
    root = CostCode(org_id=org, code="R", name="Örnek kök")
    session.add(root)
    await session.flush()
    a = CostCode(org_id=org, parent_id=root.id, code="R.A", name="Örnek A")
    b = CostCode(org_id=org, parent_id=root.id, code="R.B", name="Örnek B")
    session.add_all([a, b])
    await session.flush()

    budget = await cost.create_budget(session, ctx, BudgetCreate.model_validate({
        "project_id": project, "lines": [{"cost_code_id": a.id, "amount": "1500000"},
                                         {"cost_code_id": b.id, "amount": "90000"}],
    }))  # fmt: skip
    await _import(session, ctx, cost.BUDGET_DOC, budget.id)

    # contract on A: 800 000, claimed 200 000, 50 000 of it paid
    k = await contract.create_contract(session, ctx, ContractCreate(
        project_id=project, number="2", party_id=party, unit_id=a.id, amount=D("800000.00"),
    ))  # fmt: skip
    claim = await contract.record_claim(
        session, ctx, k.id, ClaimCreate(period_end=date(2026, 11, 30), gross=D("200000.00"))
    )
    await _import(session, ctx, contract.CONTRACT_DOC, k.id)
    await _import(session, ctx, contract.CLAIM_DOC, claim.id)
    paid_claim = await finance.create_payment(
        session, ctx, payment_input(env, "50000.00", ("claim", claim.id, "50000.00"))
    )
    await approve(session, ctx, paid_claim.id)

    # order on B: 4 × 25 000 net, 2.5 delivered, 60 000 paid (VAT included)
    order = await procurement.create_order(session, ctx, OrderCreate.model_validate({
        "project_id": project, "party_id": party, "order_date": "2026-12-10",
        "lines": [{"description": "Demir", "quantity": "4", "unit": "ton",
                   "unit_price": "25000", "cost_code_id": b.id}],
    }))  # fmt: skip
    await _import(session, ctx, procurement.ORDER_DOC, order.id)
    [line] = (await procurement.get_order(session, ctx, order.id)).lines
    await procurement.record_delivery(session, ctx, DeliveryCreate.model_validate({
        "order_id": order.id, "delivered_on": "2026-12-12",
        "lines": [{"order_line_id": line.line.id, "quantity": "2.5"}],
    }))  # fmt: skip
    paid_order = await finance.create_payment(
        session, ctx, payment_input(env, "60000.00", ("purchase_order", order.id, "60000.00"))
    )
    await approve(session, ctx, paid_order.id)

    # expense on A (approved, unpaid) and a draft one that does not count
    for status in ("approved", "draft"):
        expense = await cost.create_expense(session, ctx, ExpenseCreate.model_validate({
            "project_id": project, "party_id": party, "expense_date": "2026-12-10",
            "cost_code_id": a.id, "description": "Örnek harç", "net": "1000.05",
            "vat_rate": "0.20",
        }))  # fmt: skip
        if status == "approved":
            await _import(session, ctx, cost.EXPENSE_DOC, expense.id)

    got = await cost.project_cost(session, ctx, project)
    assert got.budget_id == budget.id
    assert got.own[a.id] == CostFigures(
        budget=D("1500000.00"), commitment=D("801000.05"), actual=D("201000.05"),
        remaining=D("600000.00"), uncommitted=D("698999.95"), forecast=D("1500000.00"),
        variance=D("0.00"), paid=D("50000.00"),
    )  # fmt: skip
    assert got.own[b.id] == CostFigures(
        budget=D("90000.00"), commitment=D("100000.00"), actual=D("62500.00"),
        remaining=D("37500.00"), uncommitted=D("0.00"), forecast=D("100000.00"),
        variance=D("-10000.00"), paid=D("60000.00"),
    )  # fmt: skip
    r = got.rolled[root.id]
    assert (r.budget, r.forecast, r.variance, r.paid) == (
        D("1590000.00"), D("1600000.00"), D("-10000.00"), D("110000.00")
    )  # fmt: skip
    # env's contract has no unit: 1 000 000 committed, 100 000 claimed, unpaid
    assert got.unassigned is not None
    assert (got.unassigned.commitment, got.unassigned.actual, got.unassigned.forecast) == (
        D("1000000.00"), D("100000.00"), D("1000000.00")
    )  # fmt: skip
    t = got.totals
    assert (t.budget, t.commitment, t.actual, t.forecast, t.variance, t.paid) == (
        D("1590000.00"), D("1901000.05"), D("363500.05"), D("2600000.00"),
        D("-1010000.00"), D("110000.00"),
    )  # fmt: skip
    assert sorted(s.source.kind for s in got.sources) == [
        "contract", "contract", "expense", "purchase_order"
    ]  # fmt: skip


async def test_contract_and_budget_on_different_levels(
    session: AsyncSession, env: dict[str, Any]
) -> None:
    """The hint names both codes; the forecast rule itself stays (D-116)."""
    ctx = ServiceContext(org_id=env["org"].id, user_id=uuid.uuid4(), org_permissions=PERMS)
    org, project, party = env["org"].id, env["project"].id, env["party"].id
    root = CostCode(org_id=org, code="R", name="Örnek kök")
    session.add(root)
    await session.flush()
    a = CostCode(org_id=org, parent_id=root.id, code="R.A", name="Örnek A")
    session.add(a)
    await session.flush()
    k = await contract.create_contract(session, ctx, ContractCreate(
        project_id=project, number="2", party_id=party, unit_id=root.id, amount=D("800.00"),
    ))  # fmt: skip
    await _import(session, ctx, contract.CONTRACT_DOC, k.id)
    draft = await cost.create_budget(session, ctx, BudgetCreate.model_validate({
        "project_id": project, "lines": [{"cost_code_id": a.id, "amount": "1000"}],
    }))  # fmt: skip
    assert (await cost.project_cost(session, ctx, project)).mismatches == []  # not approved yet
    [hint] = (await cost.project_cost(session, ctx, project, draft.id)).mismatches
    assert (hint.code, hint.budget_codes, hint.overlap) == (root.id, (a.id,), D("800.00"))
    await _import(session, ctx, cost.BUDGET_DOC, draft.id)
    got = await cost.project_cost(session, ctx, project)
    assert got.mismatches == [hint]
    assert got.rolled[root.id].forecast == D("1800.00")

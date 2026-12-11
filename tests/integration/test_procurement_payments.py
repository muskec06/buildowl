"""procurement + finance together: a payment settles a purchase order (order → delivery →
payment), and an order that live payments settle cannot be cancelled."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import documents
from buildowl.core.context import ServiceContext
from buildowl.core.models import CostCode
from buildowl.modules.finance import service as finance
from buildowl.modules.finance.service import InvalidTarget, TargetHasPayments
from buildowl.modules.procurement import service as procurement
from buildowl.modules.procurement.schemas import DeliveryCreate, OrderCreate
from tests.integration.conftest import ALL, approve, payment_input

pytestmark = pytest.mark.db
D = Decimal
PROCUREMENT = frozenset({
    "procurement.read", "procurement.order.write", "procurement.order.approve",
    "procurement.delivery.write",
})  # fmt: skip


async def _order(session: AsyncSession, env: dict[str, Any], ctx: ServiceContext) -> uuid.UUID:
    code = await session.scalar(select(CostCode.id).where(CostCode.org_id == env["org"].id))
    data = OrderCreate.model_validate({
        "project_id": env["project"].id, "party_id": env["party"].id, "order_date": "2026-12-10",
        "lines": [{"description": "Demir Ø12", "quantity": "4", "unit": "ton",
                   "unit_price": "25000", "cost_code_id": code}],
    })  # fmt: skip
    order = await procurement.create_order(session, ctx, data)
    return order.id


async def test_order_delivery_payment(session: AsyncSession, env: dict[str, Any]) -> None:
    buyer = ServiceContext(org_id=env["org"].id, user_id=uuid.uuid4(),
                           org_permissions=ALL | PROCUREMENT)  # fmt: skip
    manager = ServiceContext(org_id=env["org"].id, user_id=uuid.uuid4(),
                             org_permissions=ALL | PROCUREMENT)  # fmt: skip
    order_id = await _order(session, env, buyer)
    draft = payment_input(env, "60000.00", ("purchase_order", order_id, "60000.00"))
    with pytest.raises(InvalidTarget):  # not approved yet: nothing to pay
        await finance.create_payment(session, buyer, draft)

    doc = await procurement.submit_order(session, buyer, order_id)
    assert doc.amount == D("120000.00")  # 4 × 25 000 + 20 % VAT
    await documents.approve(session, manager, doc)
    open_ = await finance.open_targets(session, buyer, env["project"].id, env["party"].id)
    [order_target] = [t for t, _, _ in open_ if t.kind == "purchase_order"]
    assert (order_target.due, order_target.contract_id) == (D("120000.00"), None)
    assert order_target.order_no and order_target.order_no.startswith("SPR-")

    [line] = (await procurement.get_order(session, buyer, order_id)).lines
    await procurement.record_delivery(session, buyer, DeliveryCreate.model_validate({
        "order_id": order_id, "delivered_on": date(2026, 12, 12), "waybill_no": "IRS-9",
        "lines": [{"order_line_id": line.line.id, "quantity": "2.5"}],
    }))  # fmt: skip

    payment = await finance.create_payment(session, buyer, draft)
    await approve(session, buyer, payment.id)
    _, _, allocations = await finance.get_payment(session, buyer, payment.id)
    [(alloc, target, left, exceeds)] = await finance.allocation_status(session, buyer, allocations)
    assert (alloc.contract_id, target and target.due, left, exceeds) == (
        None, D("120000.00"), D("60000.00"), False
    )  # fmt: skip
    after = await finance.open_targets(session, buyer, env["project"].id, env["party"].id)
    assert [(a, o) for t, a, o in after if t.kind == "purchase_order"] == [
        (D("60000.00"), D("60000.00"))
    ]  # fmt: skip

    # the order's deliveries and its payment both veto cancelling it
    order_doc = await documents.get_document(session, buyer, procurement.ORDER_DOC, order_id)
    with pytest.raises((TargetHasPayments, procurement.OrderHasDeliveries)):
        async with session.begin_nested():
            await documents.cancel(session, manager, order_doc, "vazgeçildi")


async def test_payment_vetoes_cancel(session: AsyncSession, env: dict[str, Any]) -> None:
    buyer = ServiceContext(org_id=env["org"].id, user_id=uuid.uuid4(),
                           org_permissions=ALL | PROCUREMENT)  # fmt: skip
    order_id = await _order(session, env, buyer)
    doc = await documents.get_document(session, buyer, procurement.ORDER_DOC, order_id)
    await documents.import_approved(session, buyer, doc, "test")
    payment = payment_input(env, "1000.00", ("purchase_order", order_id, "1000.00"))
    await finance.create_payment(session, buyer, payment)  # a draft payment is live too
    with pytest.raises(TargetHasPayments):
        async with session.begin_nested():
            await documents.cancel(session, buyer, doc, "vazgeçildi")

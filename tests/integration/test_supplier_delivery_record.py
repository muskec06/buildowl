"""procurement + supplier: the firm's delivery record comes from its approved orders."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import documents
from buildowl.core.context import ServiceContext
from buildowl.core.models import CostCode
from buildowl.core.modules import set_module_enabled
from buildowl.core.orgtime import local_today
from buildowl.modules.procurement import service as procurement
from buildowl.modules.procurement.schemas import DeliveryCreate, OrderCreate
from buildowl.modules.supplier import service as supplier
from tests.integration.conftest import ALL

pytestmark = pytest.mark.db
PERMS = ALL | {
    "procurement.read", "procurement.order.write", "procurement.order.approve",
    "procurement.delivery.write", "supplier.read", "supplier.evaluate",
}  # fmt: skip


async def test_delivery_record(session: AsyncSession, env: dict[str, Any]) -> None:
    ctx = ServiceContext(org_id=env["org"].id, user_id=uuid.uuid4(), org_permissions=PERMS)
    code = await session.scalar(select(CostCode.id).where(CostCode.org_id == env["org"].id))
    today = await local_today(session, env["org"].id)

    async def order(due: date) -> uuid.UUID:
        data = OrderCreate.model_validate({
            "project_id": env["project"].id, "party_id": env["party"].id,
            "order_date": due - timedelta(days=10), "delivery_due": due,
            "lines": [{"description": "Demir", "quantity": "2", "unit": "ton",
                       "unit_price": "100", "cost_code_id": code}],
        })  # fmt: skip
        created = await procurement.create_order(session, ctx, data)
        doc = await documents.get_document(session, ctx, procurement.ORDER_DOC, created.id)
        await documents.import_approved(session, ctx, doc, "test")
        return created.id

    late = await order(today - timedelta(days=10))
    st = await procurement.get_order(session, ctx, late)
    await procurement.record_delivery(session, ctx, DeliveryCreate.model_validate({
        "order_id": late, "delivered_on": today - timedelta(days=6),
        "lines": [{"order_line_id": st.lines[0].line.id, "quantity": "2"}],
    }))  # fmt: skip
    await order(today + timedelta(days=5))  # not due yet: on time

    summary = await supplier.evaluations(session, ctx, env["party"].id)
    assert summary.delivery is not None
    record = summary.delivery
    assert (record.orders, record.late, record.on_time, str(record.average_delay)) == (
        2, 1, 1, "4.00"
    )  # fmt: skip

    await set_module_enabled(session, env["org"].id, "procurement", False)
    assert (await supplier.evaluations(session, ctx, env["party"].id)).delivery is None

"""Cash flow of a project: payments, our cheques and open claim debt together (D-105)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from io import BytesIO
from typing import Any

import openpyxl
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import ChequeStatus, PaymentMethod
from buildowl.core import documents
from buildowl.core.context import ServiceContext
from buildowl.modules.finance import cashflow, cheques, service
from buildowl.modules.finance.schemas import ChequeCreate, ChequeMove
from tests.integration.conftest import approve, payment_input

pytestmark = pytest.mark.db
D = Decimal
ALL_CASH = frozenset({"finance.cheque.write"})


async def _paid(session: AsyncSession, env: dict[str, Any], amount: str, on: str,
                method: str = "transfer", *alloc: tuple[str, Any, str]) -> Any:  # fmt: skip
    data = payment_input(env, amount, *alloc)
    data.payment_date, data.method = date.fromisoformat(on), PaymentMethod(method)
    payment = await service.create_payment(session, env["ctx"], data)
    await approve(session, env["ctx"], payment.id)
    return payment


async def _cheque(session: AsyncSession, ctx: ServiceContext, env: dict[str, Any], amount: str,
                  due: str, **kw: Any) -> Any:  # fmt: skip
    return await cheques.create_cheque(session, ctx, ChequeCreate.model_validate({
        "direction": "issued", "project_id": env["project"].id, "bank": "Örnek Bank",
        "cheque_no": due, "drawer": "Biz", "party_id": env["party"].id, "due_date": due,
        "amount": amount, **kw,
    }))  # fmt: skip


async def test_cash_flow_from_payments_and_cheques(
    session: AsyncSession, env: dict[str, Any]
) -> None:
    # no user id: cheque history keeps a real user reference
    ctx = ServiceContext(
        org_id=env["org"].id, org_permissions=env["ctx"].org_permissions | ALL_CASH
    )
    env["ctx"] = ctx
    claim = env["claim"]
    await _paid(session, env, "60000.00", "2026-11-15", "transfer", ("claim", claim.id, "60000.00"))
    by_cheque = await _paid(session, env, "30000.00", "2026-12-01", "cheque",
                            ("claim", claim.id, "30000.00"))  # fmt: skip
    await _cheque(session, ctx, env, "30000.00", "2027-01-31", payment_id=str(by_cheque.id))
    await service.create_payment(session, ctx, payment_input(env, "999.00"))  # draft: not cash
    cancelled = await _paid(session, env, "500.00", "2026-11-20")
    doc = await documents.get_document(session, ctx, service.PAYMENT_DOC, cancelled.id)
    await documents.cancel(session, ctx, doc, "yanlış")
    bounced = await _cheque(session, ctx, env, "5000.00", "2026-12-20")
    await cheques.move_cheque(session, ctx, bounced.id, ChequeMove(status=ChequeStatus.BOUNCED))
    cashed = await _cheque(session, ctx, env, "7000.00", "2026-12-10")
    await cheques.move_cheque(session, ctx, cashed.id, ChequeMove(status=ChequeStatus.PAID))

    flow = await cashflow.project_cash_flow(session, ctx, env["project"].id)
    assert [(m.month.isoformat(), m.paid, m.scheduled, m.cumulative) for m in flow.months] == [
        ("2026-11-30", D("60000.00"), D(0), D("60000.00")),
        ("2026-12-31", D("7000.00"), D(0), D("67000.00")),  # the cheque payment is not here
        ("2027-01-31", D(0), D("30000.00"), D("97000.00")),  # ...but on its cheque's due date
    ]
    assert flow.total == D("97000.00")
    assert flow.open_debt == D("13552.00")  # payable 103 552 - 90 000 allocated

    assert [(x.source, x.paid, x.scheduled) for x in flow.sources] == [
        ("claim", D("60000.00"), D("30000.00")),  # the cheque follows its payment's allocation
        ("other", D("7000.00"), D(0)),
    ]

    window = await cashflow.project_cash_flow(
        session, ctx, env["project"].id, date(2026, 12, 1), date(2026, 12, 31)
    )
    assert (window.opening, window.total) == (D("60000.00"), D("7000.00"))
    book = openpyxl.load_workbook(BytesIO(cashflow.to_xlsx(flow, amounts=True)))
    rows = [[c.value for c in r] for r in book.active.iter_rows(min_row=4)]  # type: ignore[union-attr]
    assert rows[0][1:] == [60000, 0, 60000, 60000, 60000, 0, 0, 0, 0, 0]
    assert rows[-1][4] == 13552
    masked = openpyxl.load_workbook(BytesIO(cashflow.to_xlsx(flow, amounts=False)))
    assert all(
        v is None for v in [c.value for c in next(iter(masked.active.iter_rows(min_row=4)))][1:]
    )  # type: ignore[union-attr]

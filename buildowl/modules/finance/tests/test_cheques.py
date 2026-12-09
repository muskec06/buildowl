from __future__ import annotations

import uuid
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import ChequeDirection, ChequeStatus
from buildowl.core.context import PermissionDenied, ServiceContext
from buildowl.core.documents import InvalidTransition
from buildowl.core.models import AuditLog, Party
from buildowl.core.modules import load_modules
from buildowl.core.orgtime import local_today
from buildowl.core.seed import seed
from buildowl.modules.finance import cheques, service
from buildowl.modules.finance.schemas import (
    ChequeCreate,
    ChequeFilter,
    ChequeMove,
    PaymentCreate,
)

pytestmark = pytest.mark.db
D = Decimal
ALL = frozenset({"finance.read", "finance.payment.write", "finance.cheque.write",
                 "core.amounts.read"})  # fmt: skip


@pytest.fixture
async def env(session: AsyncSession) -> dict[str, Any]:
    load_modules()
    result = await seed(session)
    org = result.org
    a, b = Party(org_id=org.id, name="Örnek Müşteri"), Party(org_id=org.id, name="Örnek Taşeron 1")
    session.add_all([a, b])
    await session.flush()
    ctx = ServiceContext(org_id=org.id, user_id=None, org_permissions=ALL)
    today = await local_today(session, org.id)
    return {"org": org, "project": result.project, "a": a, "b": b, "ctx": ctx, "today": today}


def _cheque(env: dict[str, Any], direction: str, party: str, **kw: Any) -> ChequeCreate:
    return ChequeCreate.model_validate({
        "direction": direction, "bank": "Örnek Bank", "cheque_no": "0001", "drawer": "Keşideci",
        "party_id": env[party].id, "due_date": env["today"] + timedelta(days=30),
        "amount": "5000.00",
    } | kw)  # fmt: skip


async def _payment(env: dict[str, Any], party: str, amount: str = "5000.00",
                   method: str = "cheque") -> uuid.UUID:  # fmt: skip
    data = PaymentCreate.model_validate({
        "project_id": env["project"].id, "party_id": env[party].id,
        "payment_date": env["today"].isoformat(), "amount": amount, "method": method,
    })  # fmt: skip
    return (await service.create_payment(env["session"], env["ctx"], data)).id


async def test_received_cheque_endorsed_then_paid(
    session: AsyncSession, env: dict[str, Any]
) -> None:
    env["session"] = session
    ctx = env["ctx"]
    cheque = await cheques.create_cheque(session, ctx, _cheque(env, "received", "a"))
    assert cheque.status == ChequeStatus.PORTFOLIO
    with pytest.raises(InvalidTransition):  # endorsing needs the receiving party
        await cheques.move_cheque(session, ctx, cheque.id, ChequeMove(status=ChequeStatus.ENDORSED))
    with pytest.raises(InvalidTransition):  # party only when endorsing
        await cheques.move_cheque(
            session, ctx, cheque.id, ChequeMove(status=ChequeStatus.PAID, party_id=env["b"].id)
        )
    payment_id = await _payment(env, "b")
    await cheques.move_cheque(
        session, ctx, cheque.id,
        ChequeMove(status=ChequeStatus.ENDORSED, party_id=env["b"].id, payment_id=payment_id,
                   on=env["today"] - timedelta(days=3)),
    )  # fmt: skip
    assert (cheque.status, cheque.party_id, cheque.payment_id) == (
        ChequeStatus.ENDORSED, env["b"].id, payment_id
    )  # fmt: skip
    assert cheque.project_id == env["project"].id  # taken from the payment
    with pytest.raises(cheques.ChequeDateOrder):  # before the endorsement
        await cheques.move_cheque(
            session, ctx, cheque.id,
            ChequeMove(status=ChequeStatus.PAID, on=env["today"] - timedelta(days=4)),
        )  # fmt: skip
    with pytest.raises(cheques.ChequeDateOrder):  # in the future
        await cheques.move_cheque(
            session, ctx, cheque.id,
            ChequeMove(status=ChequeStatus.PAID, on=env["today"] + timedelta(days=1)),
        )  # fmt: skip
    await cheques.move_cheque(session, ctx, cheque.id, ChequeMove(status=ChequeStatus.PAID))
    with pytest.raises(InvalidTransition):  # paid is final
        await cheques.move_cheque(session, ctx, cheque.id, ChequeMove(status=ChequeStatus.RETURNED))
    _, events = await cheques.get_cheque(session, ctx, cheque.id)
    assert [(e.from_status, e.to_status) for e in events] == [
        (None, "portfolio"), ("portfolio", "endorsed"), ("endorsed", "paid")
    ]  # fmt: skip
    audited = await session.scalar(
        select(AuditLog.id).where(AuditLog.entity == "finance_cheque", AuditLog.action == "update")
    )
    assert audited is not None


async def test_cheque_payment_link(session: AsyncSession, env: dict[str, Any]) -> None:
    env["session"] = session
    ctx = env["ctx"]
    bad = [
        _cheque(env, "issued", "b", payment_id=str(await _payment(env, "b", "4999.99"))),
        _cheque(env, "issued", "b", payment_id=str(await _payment(env, "b", method="transfer"))),
        _cheque(env, "issued", "a", payment_id=str(await _payment(env, "b"))),
        _cheque(env, "received", "b", payment_id=str(await _payment(env, "b"))),
    ]
    for data in bad:
        with pytest.raises(cheques.InvalidChequeLink):
            await cheques.create_cheque(session, ctx, data)
    payment_id = await _payment(env, "b")
    issued = await cheques.create_cheque(
        session, ctx, _cheque(env, "issued", "b", payment_id=str(payment_id))
    )
    assert (issued.status, issued.payment_id) == (ChequeStatus.ISSUED, payment_id)
    with pytest.raises(cheques.InvalidChequeLink):  # one cheque per payment
        await cheques.create_cheque(
            session, ctx, _cheque(env, "issued", "b", cheque_no="2", payment_id=str(payment_id))
        )

    reader = ServiceContext(org_id=env["org"].id, org_permissions=frozenset({"finance.read"}))
    with pytest.raises(PermissionDenied):
        await cheques.create_cheque(session, reader, _cheque(env, "received", "a"))


async def test_overdue_filter(session: AsyncSession, env: dict[str, Any]) -> None:
    ctx, today = env["ctx"], env["today"]
    late = await cheques.create_cheque(
        session,
        ctx,
        _cheque(env, "received", "a", due_date=(today - timedelta(days=1)).isoformat()),
    )
    await cheques.create_cheque(session, ctx, _cheque(env, "received", "a", cheque_no="2"))
    paid = await cheques.create_cheque(
        session, ctx,
        _cheque(env, "issued", "b", cheque_no="3", due_date=str(today - timedelta(days=9))),
    )  # fmt: skip
    await cheques.move_cheque(session, ctx, paid.id, ChequeMove(status=ChequeStatus.PAID))
    found = await cheques.list_cheques(session, ctx, ChequeFilter(overdue=True), today)
    assert [c.id for c in found] == [late.id] and cheques.overdue(late, today)
    assert not cheques.overdue(paid, today)
    by_direction = ChequeFilter(direction=ChequeDirection.ISSUED)
    issued = await cheques.list_cheques(session, ctx, by_direction, today)
    assert [c.id for c in issued] == [paid.id]
    window = ChequeFilter(due_from=today, due_to=today + timedelta(days=30))
    assert len(await cheques.list_cheques(session, ctx, window, today)) == 1

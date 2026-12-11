"""finance + contract together: allocations, summaries, vetoes (module tests may not import
another module, so this lives outside both packages)."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import documents
from buildowl.core.context import PermissionDenied, ServiceContext
from buildowl.core.documents import DocumentLocked
from buildowl.core.modules import set_module_enabled
from buildowl.core.providers import gather
from buildowl.modules.contract import service as contract
from buildowl.modules.contract import summary
from buildowl.modules.finance import service
from buildowl.modules.finance.schemas import PaymentFilter, PaymentUpdate
from tests.integration.conftest import approve, payment_input

pytestmark = pytest.mark.db
D = Decimal
TODAY = date(2026, 12, 9)


async def test_allocation_changes_contract_summary(
    session: AsyncSession, env: dict[str, Any]
) -> None:
    ctx, k, claim = env["ctx"], env["contract"], env["claim"]
    assert claim.payable == D("103552.00")
    before = await contract.contract_summary(session, ctx, k.id, TODAY)
    assert (before.advance_paid, before.remaining_debt) == (D(0), D("103552.00"))
    assert "advance_offset_exceeds_paid" in before.warnings  # offset 10 000, nothing paid yet

    payment = await service.create_payment(
        session, ctx,
        payment_input(env, "200000.00", ("claim", claim.id, "60000.00"),
                 ("advance", k.id, "100000.00")),
    )  # fmt: skip
    live = await contract.contract_summary(session, ctx, k.id, TODAY)  # drafts count here
    assert (live.advance_paid, live.claim_payments) == (D("100000.00"), D("60000.00"))
    assert live.remaining_debt == D("43552.00") and live.remaining_advance == D("90000.00")
    assert "advance_offset_exceeds_paid" not in live.warnings

    async def project_debt() -> Decimal:
        rows = await summary.load_project(session, ctx, env["project"].id, "approved", TODAY)
        return rows[0][2].remaining_debt

    assert await project_debt() == D("103552.00")  # approved basis: draft payment left out
    await approve(session, ctx, payment.id)
    assert await project_debt() == D("43552.00")

    _, _, allocations = await service.get_payment(session, ctx, payment.id)
    status = {
        a.kind: [t.due if t else None, o, x]
        for a, t, o, x in await service.allocation_status(session, ctx, allocations)
    }
    assert status["claim"] == [D("103552.00"), D("43552.00"), False]
    assert status["advance"] == [D("100000.00"), D("0.00"), False]

    by_contract = await service.list_payments(session, ctx, PaymentFilter(contract_id=k.id))
    assert [p.id for p, *_ in by_contract] == [payment.id]
    assert await service.list_payments(session, ctx, PaymentFilter(contract_id=uuid.uuid4())) == []


async def test_allocation_rules(session: AsyncSession, env: dict[str, Any]) -> None:
    ctx, k, claim = env["ctx"], env["contract"], env["claim"]
    with pytest.raises(service.AllocationExceedsPayment):
        await service.create_payment(
            session, ctx, payment_input(env, "10.00", ("claim", claim.id, "10.01"))
        )
    for bad in (("claim", uuid.uuid4(), "1.00"), ("advance", claim.id, "1.00")):
        with pytest.raises(service.InvalidTarget):
            await service.create_payment(session, ctx, payment_input(env, "10.00", bad))
    wrong_party = payment_input(env, "10.00", ("claim", claim.id, "1.00"))
    wrong_party.party_id = env["other"].id
    with pytest.raises(service.InvalidTarget):
        await service.create_payment(session, ctx, wrong_party)

    # over-allocation across payments is a warning, not a refusal
    first = await service.create_payment(
        session, ctx, payment_input(env, "100000.00", ("claim", claim.id, "100000.00"))
    )
    second = await service.create_payment(
        session, ctx, payment_input(env, "20000.00", ("claim", claim.id, "20000.00"))
    )
    _, _, allocations = await service.get_payment(session, ctx, second.id)
    [(_, target, open_, exceeds)] = await service.allocation_status(session, ctx, allocations)
    assert target is not None and target.period_end == date(2026, 11, 30)
    assert (target.due, open_, exceeds) == (D("103552.00"), D("-16448.00"), True)
    picker = await service.open_targets(session, ctx, env["project"].id, env["party"].id)
    assert [(t.kind, t.contract_no, allocated, left) for t, allocated, left in picker] == [
        ("advance", "1", D(0), D("100000.00")),
        ("claim", "1", D("120000.00"), D("-16448.00")),
    ]
    mine = await service.open_targets(session, ctx, env["project"].id, env["party"].id, second.id)
    assert mine[1][1:] == (D("100000.00"), D("3552.00"))  # without this payment's own share

    # draft edit: allocations replaced, checked against the new amount
    with pytest.raises(service.AllocationExceedsPayment):
        await service.update_payment(session, ctx, first.id, PaymentUpdate(amount=D("5.00")))
    changed = await service.update_payment(
        session, ctx, first.id,
        PaymentUpdate.model_validate({"amount": "5.00", "allocations": [
            {"kind": "advance", "target_id": str(k.id), "amount": "5.00"}]}),
    )  # fmt: skip
    _, _, allocations = await service.get_payment(session, ctx, changed.id)
    assert [(a.kind, a.amount) for a in allocations] == [("advance", D("5.00"))]
    await approve(session, ctx, first.id)
    with pytest.raises(DocumentLocked):
        await service.update_payment(session, ctx, first.id, PaymentUpdate(amount=D("6.00")))

    reader = ServiceContext(org_id=env["org"].id, org_permissions=frozenset({"finance.read"}))
    with pytest.raises(PermissionDenied):
        await service.create_payment(session, reader, payment_input(env, "1.00"))


async def test_paid_claim_cannot_be_cancelled(session: AsyncSession, env: dict[str, Any]) -> None:
    ctx, claim = env["ctx"], env["claim"]
    payment = await service.create_payment(
        session, ctx, payment_input(env, "1000.00", ("claim", claim.id, "1000.00"))
    )
    claim_doc = await documents.get_document(session, ctx, "contract.claim", claim.id)
    with pytest.raises(service.TargetHasPayments):
        async with session.begin_nested():
            await documents.cancel(session, ctx, claim_doc, "yanlış")
    await session.refresh(claim_doc)
    pay_doc = await documents.get_document(session, ctx, service.PAYMENT_DOC, payment.id)
    await documents.cancel(session, ctx, pay_doc, "yanlış")
    await documents.cancel(session, ctx, claim_doc, "yanlış")
    assert claim_doc.status == documents.Status.CANCELLED
    with pytest.raises(service.InvalidTarget):  # a cancelled claim takes no payment
        await service.create_payment(
            session, ctx, payment_input(env, "1.00", ("claim", claim.id, "1.00"))
        )


async def test_without_finance_contract_sees_no_payments(
    session: AsyncSession, env: dict[str, Any]
) -> None:
    ctx, k = env["ctx"], env["contract"]
    payment = await service.create_payment(
        session, ctx, payment_input(env, "100.00", ("advance", k.id, "100.00"))
    )
    await approve(session, ctx, payment.id)
    assert (await contract.contract_summary(session, ctx, k.id, TODAY)).advance_paid == D("100.00")
    await set_module_enabled(session, env["org"].id, "finance", False)
    assert (
        await gather(session, ctx, "contract.payments", contract_ids=[k.id], statuses=["approved"])
        == []
    )
    assert (await contract.contract_summary(session, ctx, k.id, TODAY)).advance_paid == D(0)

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
from buildowl.core.models import Party
from buildowl.core.modules import load_modules, set_module_enabled
from buildowl.core.providers import gather
from buildowl.core.seed import seed
from buildowl.modules.contract import service as contract
from buildowl.modules.contract import summary
from buildowl.modules.contract.schemas import ClaimCreate, ContractCreate
from buildowl.modules.finance import service
from buildowl.modules.finance.schemas import PaymentCreate, PaymentUpdate

pytestmark = pytest.mark.db
D = Decimal
TODAY = date(2026, 12, 9)
ALL = frozenset({
    "contract.read", "contract.write", "contract.approve", "contract.claim.write",
    "contract.claim.approve", "core.amounts.read", "finance.read", "finance.payment.write",
    "finance.payment.approve",
})  # fmt: skip


@pytest.fixture
async def env(session: AsyncSession) -> dict[str, Any]:
    """Approved contract (advance 100 000) with one approved claim (payable 103 552.00)."""
    load_modules()
    result = await seed(session)
    org, project = result.org, result.project
    party, other = Party(org_id=org.id, name="Örnek Taşeron 1"), Party(org_id=org.id, name="B")
    session.add_all([party, other])
    await session.flush()
    ctx = ServiceContext(org_id=org.id, user_id=uuid.uuid4(), org_permissions=ALL)
    k = await contract.create_contract(
        session, ctx,
        ContractCreate(project_id=project.id, number="1", party_id=party.id,
                       amount=D("1000000.00"), advance=D("100000.00")),
    )  # fmt: skip
    claim = await contract.record_claim(
        session, ctx, k.id, ClaimCreate(period_end=date(2026, 11, 30), gross=D("100000.00"))
    )
    for code, entity in (("contract.contract", k.id), ("contract.claim", claim.id)):
        doc = await documents.get_document(session, ctx, code, entity)
        await documents.import_approved(session, ctx, doc, "test")
    return {"org": org, "project": project, "party": party, "other": other, "ctx": ctx,
            "contract": k, "claim": claim}  # fmt: skip


def _payment(env: dict[str, Any], amount: str, *allocations: tuple[str, Any, str]) -> PaymentCreate:
    return PaymentCreate.model_validate({
        "project_id": env["project"].id, "party_id": env["party"].id,
        "payment_date": "2026-12-05", "amount": amount, "method": "transfer",
        "allocations": [{"kind": k, "target_id": t, "amount": a} for k, t, a in allocations],
    })  # fmt: skip


async def _approve(session: AsyncSession, ctx: ServiceContext, payment_id: uuid.UUID) -> None:
    doc = await documents.get_document(session, ctx, service.PAYMENT_DOC, payment_id)
    await documents.import_approved(session, ctx, doc, "test")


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
        _payment(env, "200000.00", ("claim", claim.id, "60000.00"),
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
    await _approve(session, ctx, payment.id)
    assert await project_debt() == D("43552.00")

    _, _, allocations = await service.get_payment(session, ctx, payment.id)
    status = {
        a.kind: rest for a, *rest in await service.allocation_status(session, ctx, allocations)
    }
    assert status["claim"] == [D("103552.00"), D("43552.00"), False]
    assert status["advance"] == [D("100000.00"), D("0.00"), False]


async def test_allocation_rules(session: AsyncSession, env: dict[str, Any]) -> None:
    ctx, k, claim = env["ctx"], env["contract"], env["claim"]
    with pytest.raises(service.AllocationExceedsPayment):
        await service.create_payment(
            session, ctx, _payment(env, "10.00", ("claim", claim.id, "10.01"))
        )
    for bad in (("claim", uuid.uuid4(), "1.00"), ("advance", claim.id, "1.00")):
        with pytest.raises(service.InvalidTarget):
            await service.create_payment(session, ctx, _payment(env, "10.00", bad))
    wrong_party = _payment(env, "10.00", ("claim", claim.id, "1.00"))
    wrong_party.party_id = env["other"].id
    with pytest.raises(service.InvalidTarget):
        await service.create_payment(session, ctx, wrong_party)

    # over-allocation across payments is a warning, not a refusal
    first = await service.create_payment(
        session, ctx, _payment(env, "100000.00", ("claim", claim.id, "100000.00"))
    )
    second = await service.create_payment(
        session, ctx, _payment(env, "20000.00", ("claim", claim.id, "20000.00"))
    )
    _, _, allocations = await service.get_payment(session, ctx, second.id)
    [(_, due, open_, exceeds)] = await service.allocation_status(session, ctx, allocations)
    assert (due, open_, exceeds) == (D("103552.00"), D("-16448.00"), True)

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
    await _approve(session, ctx, first.id)
    with pytest.raises(DocumentLocked):
        await service.update_payment(session, ctx, first.id, PaymentUpdate(amount=D("6.00")))

    reader = ServiceContext(org_id=env["org"].id, org_permissions=frozenset({"finance.read"}))
    with pytest.raises(PermissionDenied):
        await service.create_payment(session, reader, _payment(env, "1.00"))


async def test_paid_claim_cannot_be_cancelled(session: AsyncSession, env: dict[str, Any]) -> None:
    ctx, claim = env["ctx"], env["claim"]
    payment = await service.create_payment(
        session, ctx, _payment(env, "1000.00", ("claim", claim.id, "1000.00"))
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
            session, ctx, _payment(env, "1.00", ("claim", claim.id, "1.00"))
        )


async def test_without_finance_contract_sees_no_payments(
    session: AsyncSession, env: dict[str, Any]
) -> None:
    ctx, k = env["ctx"], env["contract"]
    payment = await service.create_payment(
        session, ctx, _payment(env, "100.00", ("advance", k.id, "100.00"))
    )
    await _approve(session, ctx, payment.id)
    assert (await contract.contract_summary(session, ctx, k.id, TODAY)).advance_paid == D("100.00")
    await set_module_enabled(session, env["org"].id, "finance", False)
    assert (
        await gather(session, ctx, "contract.payments", contract_ids=[k.id], statuses=["approved"])
        == []
    )
    assert (await contract.contract_summary(session, ctx, k.id, TODAY)).advance_paid == D(0)

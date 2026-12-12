from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import PaymentKind, PaymentMethod
from buildowl.core import documents
from buildowl.core.context import Conflict
from buildowl.modules.contract import closeout, service
from buildowl.modules.contract.schemas import (
    ClaimCreate,
    ExtraWorkCreate,
    FinalAccountCreate,
    RetentionReleaseCreate,
)
from buildowl.modules.finance import service as finance
from buildowl.modules.finance.schemas import AllocationIn, PaymentCreate
from tests.db.fixtures import login

pytestmark = pytest.mark.db


async def _approve(session: AsyncSession, actors: dict[str, Any], doc_type: str, eid: Any) -> None:
    doc = await documents.get_document(session, actors["admin"], doc_type, eid)
    await documents.import_approved(session, actors["admin"], doc, "test")


async def _submit_approve(
    session: AsyncSession, actors: dict[str, Any], doc: documents.Document
) -> documents.Document:
    assert doc.status == documents.Status.PENDING
    return await documents.approve(session, actors["admin"], doc)


async def _code(session: AsyncSession, fn: Any) -> str:
    """Error code of a refused call; its writes are rolled back as the API's would be."""
    with pytest.raises(Conflict) as err:
        async with session.begin_nested():
            await fn
    return err.value.code


async def test_closeout_flow(session: AsyncSession, actors: dict[str, Any]) -> None:
    editor, admin = actors["editor"], actors["admin"]
    contract = actors["contract"]
    cid, project_id, party_id = contract.id, contract.project_id, contract.party_id
    order = ExtraWorkCreate(order_date=date(2026, 12, 1), amount=Decimal("250000.00"),
                            description="Örnek ek iş")  # fmt: skip
    # a draft contract takes no closeout documents
    assert await _code(session, closeout.create_extra_work(session, editor, cid, order)) == (
        "contract_not_approved"
    )
    await _approve(session, actors, service.CONTRACT_DOC, cid)

    extra, doc = await closeout.create_extra_work(session, editor, cid, order)
    assert doc.status == documents.Status.DRAFT
    terms = await service.contract_terms(session, contract)
    assert terms.extra_work == Decimal("0.00")  # only approved orders count
    doc = await closeout.submit_extra_work(session, editor, extra.id)
    assert doc.number and doc.number.startswith("EKI-")
    await _submit_approve(session, actors, doc)
    assert (await service.contract_terms(session, contract)).extra_work == Decimal("250000.00")
    summary = await service.contract_summary(session, admin, cid, date(2026, 12, 12))
    assert summary.current_amount == Decimal("5250000.00")

    claim = await service.record_claim(
        session, editor, cid, ClaimCreate(period_end=date(2026, 11, 30), gross=Decimal("50000"))
    )
    await _approve(session, actors, service.CLAIM_DOC, claim.id)
    held, claim_id = claim.retention, claim.id
    assert held > 0
    assert await closeout.releasable_amount(session, cid) == held

    too_much = RetentionReleaseCreate(release_date=date(2026, 12, 10), amount=held + 1)
    assert await _code(session, closeout.create_release(session, editor, cid, too_much)) == (
        "contract_release_exceeds"
    )
    half = (held / 2).quantize(Decimal("0.01"))
    release, rdoc = await closeout.create_release(
        session, editor, cid, RetentionReleaseCreate(release_date=date(2026, 12, 10), amount=half)
    )
    assert await closeout.releasable_amount(session, cid) == held - half
    # not a payment target until approved
    [target] = (
        await service.payment_targets(session, admin, keys=[(PaymentKind.RETENTION, release.id)])
    ).values()
    assert (target.due, target.live) == (half, False)
    rdoc = await closeout.submit_release(session, editor, release.id)
    await _submit_approve(session, actors, rdoc)
    open_ = await service.open_targets(session, admin, project_id=project_id, party_id=party_id)
    assert [t.kind for t in open_] == [PaymentKind.CLAIM, PaymentKind.RETENTION]

    # a payment settles the release; cancelling the release is then vetoed (finance)
    payment = await finance.create_payment(
        session, admin,
        PaymentCreate(project_id=project_id, party_id=party_id,
                      payment_date=date(2026, 12, 11), amount=half, method=PaymentMethod.TRANSFER,
                      allocations=[AllocationIn(kind="retention", target_id=release.id,
                                                amount=half)]),
    )  # fmt: skip
    await _approve(session, actors, "finance.payment", payment.id)
    assert (
        await _code(session, documents.cancel(session, admin, rdoc, "geri"))
        == "target_has_payments"
    )

    # final account: snapshot, then the contract is frozen
    account, fdoc = await closeout.create_final_account(
        session, editor, cid, FinalAccountCreate(account_date=date(2026, 12, 12))
    )
    assert account.current_amount == Decimal("5250000.00")
    assert account.total_gross == Decimal("50000.00")
    assert account.unbilled == Decimal("5200000.00")
    assert (account.retention_released, account.retention_held) == (half, held - half)
    assert (account.release_payments, account.release_debt) == (half, Decimal("0.00"))
    assert account.balance == account.remaining_debt
    account_id = account.id
    more = ClaimCreate(period_end=date(2026, 12, 31), gross=Decimal("1000"))
    assert (
        await _code(session, service.record_claim(session, editor, cid, more)) == "contract_closed"
    )
    assert await _code(session, closeout.create_extra_work(session, editor, cid, order)) == (
        "contract_closed"
    )
    claim_doc = await documents.get_document(session, admin, service.CLAIM_DOC, claim_id)
    assert (
        await _code(session, documents.cancel(session, admin, claim_doc, "x")) == "contract_closed"
    )
    assert await _code(session,
        closeout.create_final_account(session, editor, cid, FinalAccountCreate(
            account_date=date(2026, 12, 12)))
    ) == "contract_closed"  # fmt: skip

    fdoc = await closeout.submit_final_account(session, editor, account_id)
    assert fdoc.number and fdoc.number.startswith("KHS-")
    await _submit_approve(session, actors, fdoc)
    out = await closeout.get_closeout(session, admin, cid)
    assert out.closed and out.final_account is not None
    assert out.totals.extra_work == Decimal("250000.00")
    assert [e.status for e in out.extra_works] == ["approved"]
    assert out.final_account.balance == out.final_account.remaining_debt
    # releases stay possible after the final account (retention comes back later)
    rest = held - half
    await closeout.create_release(
        session, editor, cid, RetentionReleaseCreate(release_date=date(2027, 6, 1), amount=rest)
    )
    # the contract keeps its closeout records
    cdoc = await documents.get_document(session, admin, service.CONTRACT_DOC, cid)
    assert await _code(session, documents.cancel(session, admin, cdoc, "x")) in (
        "contract_has_claims", "target_has_payments"
    )  # fmt: skip


async def test_final_account_needs_settled_items(
    session: AsyncSession, actors: dict[str, Any]
) -> None:
    editor = actors["editor"]
    cid = actors["contract"].id
    await _approve(session, actors, service.CONTRACT_DOC, cid)
    await service.record_claim(
        session, editor, cid, ClaimCreate(period_end=date(2026, 11, 30), gross=Decimal("1000"))
    )
    data = FinalAccountCreate(account_date=date(2026, 12, 12))
    assert await _code(session, closeout.create_final_account(session, editor, cid, data)) == (
        "contract_open_items"
    )
    negative = ExtraWorkCreate(order_date=date(2026, 12, 1), amount=Decimal("-100.00"),
                               description="Örnek iş azalışı")  # fmt: skip
    extra, _ = await closeout.create_extra_work(session, editor, cid, negative)
    assert extra.amount == Decimal("-100.00")


async def test_closeout_api(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    cid = actors["contract"].id
    await _approve(session, actors, service.CONTRACT_DOC, cid)
    await login(api, "editor@example.com")
    url = f"/api/v1/contract/contracts/{cid}"
    zero = await api.post(f"{url}/extra-works", json={
        "order_date": "2026-12-01", "amount": "0", "description": "x"})  # fmt: skip
    assert zero.status_code == 422
    made = await api.post(f"{url}/extra-works", json={
        "order_date": "2026-12-01", "amount": "-1500.50", "description": "Örnek"})  # fmt: skip
    assert made.status_code == 201, made.text
    body = made.json()
    [item] = body["extra_works"]
    assert (item["amount"], item["status"], body["closed"]) == ("-1500.50", "draft", False)
    assert body["totals"] == {"extra_work": "0.00", "releasable": "0.00"}
    sent = await api.post(f"/api/v1/contract/extra-works/{item['id']}/submit")
    assert sent.json()["status"] == "pending"
    record = (await api.get(f"/api/v1/contract/closeout-records/{item['id']}")).json()
    assert (record["record"]["kind"], record["record"]["contract_id"]) == (
        "contract.extra_work", str(cid)
    )  # fmt: skip
    assert record["record"]["extra_work"]["amount"] == "-1500.50"
    assert record["document"]["status"] == "pending"
    missing = await api.get(f"/api/v1/contract/closeout-records/{cid}")
    assert missing.status_code == 404
    over = await api.post(f"{url}/retention-releases", json={
        "release_date": "2026-12-01", "amount": "1.00"})  # fmt: skip
    assert over.json()["detail"]["code"] == "contract_release_exceeds"
    fa = await api.post(f"{url}/final-account", json={"account_date": "2026-12-12"})
    assert fa.json()["detail"]["code"] == "contract_open_items"  # the order is pending
    await login(api, "pm@example.com")  # reads, but writes nothing
    assert (await api.get(f"{url}/closeout")).status_code == 200
    denied = await api.post(f"{url}/extra-works", json={
        "order_date": "2026-12-01", "amount": "1", "description": "x"})  # fmt: skip
    assert denied.status_code == 403

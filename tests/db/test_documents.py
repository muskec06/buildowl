from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import documents as docs
from buildowl.core.context import PermissionDenied, ServiceContext
from buildowl.core.db import make_engine
from buildowl.core.events import Event, bus
from buildowl.core.models import Document, Org, Party
from buildowl.core.modules import load_modules
from buildowl.core.seed import seed
from buildowl.modules.contract import service
from buildowl.modules.contract.models import Claim
from buildowl.modules.contract.schemas import ClaimCreate, ContractCreate

pytestmark = pytest.mark.db
EDIT = frozenset({"contract.read", "contract.write", "contract.claim.write", "core.amounts.read"})
APPROVE = frozenset({"contract.read", "contract.approve", "contract.claim.approve"})


@pytest.fixture
async def env(session: AsyncSession) -> dict[str, Any]:
    load_modules()
    result = await seed(session)
    party = Party(org_id=result.org.id, name="Taşeron")
    session.add(party)
    await session.flush()
    editor = ServiceContext(org_id=result.org.id, user_id=uuid.uuid4(), org_permissions=EDIT)
    approver = ServiceContext(org_id=result.org.id, user_id=uuid.uuid4(), org_permissions=APPROVE)
    contract = await service.create_contract(
        session,
        editor,
        ContractCreate(
            project_id=result.project.id, number="1", party_id=party.id, amount=Decimal("1000.00")
        ),
    )
    return {"org": result.org, "editor": editor, "approver": approver, "contract": contract}


async def _claim(session: AsyncSession, env: dict[str, Any], gross: str = "100.00") -> Claim:
    data = ClaimCreate(period_end=date(2026, 11, 30), gross=Decimal(gross))
    return await service.record_claim(session, env["editor"], env["contract"].id, data)


async def _doc(session: AsyncSession, env: dict[str, Any], claim: Claim) -> Document:
    return await docs.get_document(session, env["editor"], "contract.claim", claim.id)


async def test_lifecycle_numbers_and_events(session: AsyncSession, env: dict[str, Any]) -> None:
    editor, approver = env["editor"], env["approver"]
    seen: list[str] = []

    async def handler(event: Event, _s: Any) -> None:
        seen.append(f"{event.name}:{event.payload['number']}")

    for name in ("contract.claim.submitted", "contract.claim.approved"):
        bus.subscribe(name, handler)
    try:
        contract_doc = await docs.get_document(
            session, editor, "contract.contract", env["contract"].id
        )
        assert (contract_doc.status, contract_doc.number) == ("draft", None)
        year = datetime.now(UTC).astimezone(docs.ZoneInfo("Europe/Istanbul")).year

        first = await _doc(session, env, await _claim(session, env))
        second = await _doc(session, env, await _claim(session, env, "200.00"))
        await docs.submit(session, editor, first)
        await docs.submit(session, editor, second)
        assert (first.number, second.number) == (f"HKD-{year}-0001", f"HKD-{year}-0002")
        await docs.submit(session, editor, contract_doc)
        assert contract_doc.number == f"SOZ-{year}-0001"

        with pytest.raises(PermissionDenied):
            await docs.approve(session, editor, first)  # editor lacks approve permission
        await docs.approve(session, approver, first)
        assert first.status == "approved" and first.approved_by == approver.user_id
    finally:
        for name in ("contract.claim.submitted", "contract.claim.approved"):
            bus._handlers[name].remove((None, handler))  # pyright: ignore[reportPrivateUsage]
    assert seen == [
        f"contract.claim.submitted:HKD-{year}-0001",
        f"contract.claim.submitted:HKD-{year}-0002",
        f"contract.claim.approved:HKD-{year}-0001",
    ]


async def test_invalid_transitions(session: AsyncSession, env: dict[str, Any]) -> None:
    editor, approver = env["editor"], env["approver"]
    doc = await _doc(session, env, await _claim(session, env))
    with pytest.raises(docs.InvalidTransition):
        await docs.approve(session, approver, doc)  # draft cannot be approved
    await docs.submit(session, editor, doc)
    with pytest.raises(docs.InvalidTransition):
        await docs.submit(session, editor, doc)
    await docs.return_to_draft(session, approver, doc, "eksik ek")
    assert (doc.status, doc.status_note) == ("draft", "eksik ek")
    number = doc.number
    await docs.submit(session, editor, doc)
    assert doc.number == number  # number kept on resubmit
    with pytest.raises(docs.InvalidTransition):
        await docs.cancel(session, editor, doc, "  ")
    await docs.cancel(session, editor, doc, "yanlış giriş")
    for action in (docs.submit, docs.approve):
        with pytest.raises(docs.InvalidTransition):
            await action(session, approver if action is docs.approve else editor, doc)


async def test_only_draft_body_is_editable(session: AsyncSession, env: dict[str, Any]) -> None:
    editor, approver = env["editor"], env["approver"]
    claim = await _claim(session, env)
    doc = await _doc(session, env, claim)
    claim.note = "taslakta düzenlenebilir"
    await session.flush()

    await docs.submit(session, editor, doc)
    await docs.approve(session, approver, doc)
    with pytest.raises(docs.DocumentLocked):
        async with session.begin_nested():
            claim.gross = Decimal("999.00")
            await session.flush()
    await session.refresh(claim)
    with pytest.raises(docs.DocumentLocked):
        async with session.begin_nested():
            await session.delete(claim)
            await session.flush()
    with pytest.raises(docs.DocumentLocked):
        docs.ensure_editable(doc)

    # comments and tags stay possible on approved documents
    await docs.add_comment(session, editor, doc, "Kontrol edildi")
    await docs.set_tags(session, editor, doc, ["Kontrol", "kontrol", " "])
    assert doc.tags == ["kontrol"]
    assert [c.body for c in await docs.comments(session, editor, doc)] == ["Kontrol edildi"]


async def test_correction_cancels_and_links(session: AsyncSession, env: dict[str, Any]) -> None:
    editor, approver = env["editor"], env["approver"]
    old_claim = await _claim(session, env)
    old = await _doc(session, env, old_claim)
    await docs.submit(session, editor, old)
    await docs.approve(session, approver, old)
    new_claim = await _claim(session, env, "110.00")
    created = await _doc(session, env, new_claim)
    # the module service already created a draft for the new body; correct() links a fresh one
    await session.delete(created)
    await session.flush()
    with pytest.raises(PermissionDenied):  # cancelling approved needs the approve permission
        await docs.correct(session, editor, old, new_claim.id, "tutar hatalı")
    new = await docs.correct(session, approver | editor, old, new_claim.id, "tutar hatalı")
    assert old.status == "cancelled" and old.status_note == "tutar hatalı"
    assert new.status == "draft"
    links = await docs.links(session, editor, new)
    assert [(lk.source_id, lk.target_id, lk.kind) for lk in links] == [
        (new.id, old.id, docs.REPLACES)
    ]


async def test_history_has_field_diffs(session: AsyncSession, env: dict[str, Any]) -> None:
    editor, approver = env["editor"], env["approver"]
    claim = await _claim(session, env)
    doc = await _doc(session, env, claim)
    with editor.acting():
        claim.note = "düzeltildi"
        await session.flush()
    await docs.submit(session, editor, doc)
    await docs.approve(session, approver, doc)
    rows = await docs.history(session, editor, doc)
    changes = [(r.entity, r.action, r.changes.get("status") or r.changes.get("note")) for r in rows]
    assert ("contract_claim", "update", [None, "düzeltildi"]) in changes
    assert ("core_document", "update", ["draft", "pending"]) in changes
    assert ("core_document", "update", ["pending", "approved"]) in changes
    assert rows[-1].user_id == approver.user_id


async def test_numbers_are_unique_under_concurrency(test_database: str) -> None:
    engine = make_engine(test_database)
    org_id = uuid.uuid4()
    async with engine.begin() as conn:
        await conn.execute(Org.__table__.insert().values(id=org_id, slug=f"c-{org_id}", name="C"))

    async def take() -> str:
        async with AsyncSession(engine) as s, s.begin():
            number = await docs.next_number(s, org_id, "TST", 2026)
            await asyncio.sleep(0.01)  # hold the row lock a little
            return number

    try:
        numbers = await asyncio.gather(*(take() for _ in range(20)))
        assert sorted(numbers) == [f"TST-2026-{i:04d}" for i in range(1, 21)]
        async with AsyncSession(engine) as s, s.begin():
            assert await docs.next_number(s, org_id, "TST", 2027) == "TST-2027-0001"
    finally:
        async with engine.begin() as conn:
            await conn.execute(delete(Org.__table__).where(Org.__table__.c.id == org_id))
        await engine.dispose()


async def test_year_uses_org_timezone(session: AsyncSession, env: dict[str, Any]) -> None:
    late = datetime(2026, 12, 31, 22, 30, tzinfo=UTC)  # 01:30 on 1 Jan in Istanbul
    assert await docs._local_year(session, env["org"].id, late) == 2027  # pyright: ignore[reportPrivateUsage]
    assert (await session.scalar(select(Org.timezone).where(Org.id == env["org"].id))) == (
        "Europe/Istanbul"
    )

"""Consistency with real, committed transactions (D-142). The shared `session` / `api` fixtures
run everything in one transaction, so commit order and concurrent changes are tested here."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from buildowl.app import create_app
from buildowl.core import backup, documents, push
from buildowl.core.api.deps import current_context
from buildowl.core.context import PermissionDenied, ServiceContext
from buildowl.core.db import make_engine, make_sessionmaker
from buildowl.core.models import AuditLog, Document, Party, PushDevice, User
from buildowl.core.modules import load_modules
from buildowl.core.seed import seed
from buildowl.core.storage import MemoryStore
from buildowl.modules.finance import service as finance
from buildowl.modules.finance.models import Allocation
from buildowl.modules.finance.schemas import PaymentCreate, PaymentUpdate
from tests.db.fixtures import BASE_URL, _admin, alembic_config

pytestmark = pytest.mark.db


@dataclass
class World:
    url: str
    engine: AsyncEngine
    maker: async_sessionmaker[AsyncSession]
    project_id: uuid.UUID
    party_id: uuid.UUID
    writer: ServiceContext
    approver: ServiceContext


@pytest.fixture
def url(test_database: str) -> Iterator[str]:
    del test_database  # PostgreSQL is reachable
    db = BASE_URL.set(database=f"{BASE_URL.database}_consistency")
    asyncio.run(_admin(f'DROP DATABASE IF EXISTS "{db.database}" WITH (FORCE)'))
    asyncio.run(_admin(f'CREATE DATABASE "{db.database}"'))
    cfg = alembic_config()
    cfg.attributes["database_url"] = db.render_as_string(hide_password=False)
    command.upgrade(cfg, "head")
    yield db.render_as_string(hide_password=False)
    asyncio.run(_admin(f'DROP DATABASE IF EXISTS "{db.database}" WITH (FORCE)'))


@pytest.fixture
async def world(url: str) -> AsyncIterator[World]:
    load_modules()
    engine = make_engine(url)
    maker = make_sessionmaker(engine)
    async with maker() as s, s.begin():
        base = await seed(s)
        org = base.org.id
        users = [User(org_id=org, email=f"u{i}@ornek.test", display_name=f"U{i}") for i in (1, 2)]
        party = Party(org_id=org, name="Örnek Taşeron")
        s.add_all([*users, party])
        await s.flush()
        writer, approver = (
            ServiceContext(org_id=org, user_id=u.id, org_permissions=frozenset(p))
            for u, p in zip(
                users,
                (
                    {"finance.read", finance.WRITE, "core.files.read", "core.files.write"},
                    {"finance.read", "finance.payment.approve"},
                ),
                strict=True,
            )
        )
        found = World(url, engine, maker, base.project.id, party.id, writer, approver)
    yield found
    await engine.dispose()


async def _payment(world: World, *, submit: bool) -> tuple[uuid.UUID, uuid.UUID]:
    data = PaymentCreate(
        project_id=world.project_id, party_id=world.party_id, payment_date=date(2026, 12, 1),
        amount=Decimal("10.00"), method="transfer", allocations=[],
    )  # fmt: skip
    async with world.maker() as s, s.begin():
        payment = await finance.create_payment(s, world.writer, data)
        if submit:
            await finance.submit_payment(s, world.writer, payment.id)
        doc = await documents.get_document(s, world.writer, finance.PAYMENT_DOC, payment.id)
        return payment.id, doc.id


# --- commit before the answer ----------------------------------------------------------


async def test_failed_commit_is_not_answered_as_success(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = MemoryStore()
    app = create_app(world.engine, store)
    app.dependency_overrides[current_context] = lambda: world.writer
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    form = {"project_id": str(world.project_id)}
    async with AsyncClient(transport=transport, base_url="https://test") as api:
        up = await api.post("/api/v1/files", data=form, files={"file": ("a.pdf", b"%PDF-1.4 a")})
        assert up.status_code == 201
        content = f"/api/v1/files/{up.json()['id']}/content"

        async def broken(_self: AsyncSession) -> None:
            raise ConnectionError("database gone")

        with monkeypatch.context() as patch:
            patch.setattr(AsyncSession, "commit", broken)
            lost = await api.post(
                "/api/v1/files", data=form, files={"file": ("b.pdf", b"%PDF-1.4 b")}
            )
            gone = await api.delete(f"/api/v1/files/{up.json()['id']}")
        assert (lost.status_code, gone.status_code) == (500, 500)
        assert (await api.get(content)).content == b"%PDF-1.4 a"  # bytes were not purged

        assert (await api.delete(f"/api/v1/files/{up.json()['id']}")).status_code == 204
        assert (await api.get(content)).status_code == 404


# --- concurrent document changes -------------------------------------------------------


async def test_cancelled_document_cannot_be_approved_from_a_stale_read(world: World) -> None:
    _, doc_id = await _payment(world, submit=True)
    async with world.maker() as s1, world.maker() as s2:
        stale = await documents.get_document_by_id(s2, world.approver, doc_id)
        doc = await documents.get_document_by_id(s1, world.writer, doc_id)
        await documents.cancel(s1, world.writer, doc, "yanlış")
        await s1.commit()
        with pytest.raises(documents.InvalidTransition):
            await documents.approve(s2, world.approver, stale)


async def test_cancel_waits_for_a_running_approval(world: World) -> None:
    _, doc_id = await _payment(world, submit=True)
    async with world.maker() as s1, world.maker() as s2:
        mine = await documents.get_document_by_id(s2, world.writer, doc_id)
        doc = await documents.get_document_by_id(s1, world.approver, doc_id)
        await documents.approve(s1, world.approver, doc)
        waiting = asyncio.create_task(documents.cancel(s2, world.writer, mine, "yanlış"))
        await asyncio.sleep(0.3)
        assert not waiting.done()
        await s1.commit()
        with pytest.raises(PermissionDenied):  # approved now: cancelling needs the approver
            await waiting
    async with world.maker() as s:
        final = await s.get(Document, doc_id)
        assert final is not None and final.status == documents.Status.APPROVED


async def test_submit_uses_the_current_amount_and_edit_sees_the_lock(world: World) -> None:
    payment_id, doc_id = await _payment(world, submit=False)
    async with world.maker() as s1, world.maker() as s2, world.maker() as s3:
        for s in (s2, s3):  # both requests read the 10.00 draft first
            await finance.get_payment(s, world.writer, payment_id)
        big = PaymentUpdate(amount=Decimal("900.00"))
        await finance.update_payment(s1, world.writer, payment_id, big)
        await s1.commit()
        await finance.submit_payment(s2, world.writer, payment_id)
        await s2.commit()
        with pytest.raises(documents.DocumentLocked):
            await finance.update_payment(
                s3, world.writer, payment_id, PaymentUpdate(amount=Decimal("1.00"))
            )
    async with world.maker() as s:
        doc = await s.get(Document, doc_id)
        assert doc is not None and doc.amount == Decimal("900.00")  # picks the approval steps


# --- backup while people work ----------------------------------------------------------


async def test_backup_survives_writes_during_the_dump(
    world: World, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = backup._run

    async def run(cmd: Any, env: dict[str, str]) -> None:
        await real(cmd, env)
        if cmd[0] == "pg_dump":
            async with world.maker() as s, s.begin():
                await s.execute(text("UPDATE core_user SET display_name = 'Yeni'"))

    monkeypatch.setattr(backup, "_run", run)
    folder = await backup.create_backup(tmp_path, url=world.url, store=None)
    assert (folder / backup.MANIFEST).is_file()


# --- audit -----------------------------------------------------------------------------


async def _audit(world: World, entity: str) -> list[AuditLog]:
    async with world.maker() as s:
        query = select(AuditLog).where(AuditLog.entity == entity).order_by(AuditLog.id)
        return list(await s.scalars(query))


async def test_device_audit_names_the_user_and_hides_the_token(world: World) -> None:
    async with world.maker() as s, s.begin():
        await push.register_device(s, world.writer, "android", "tok-gizli")
    async with world.maker() as s, s.begin():
        assert await push.remove_device(s, world.writer, "tok-gizli")
    rows = await _audit(world, "core_push_device")
    assert [r.action for r in rows] == ["insert", "delete"]
    assert {r.user_id for r in rows} == {world.writer.user_id}
    assert "tok-gizli" not in str([r.changes for r in rows])


async def test_rolled_back_prune_keeps_the_invalid_token(world: World) -> None:
    async with world.maker() as s, s.begin():
        await push.register_device(s, world.writer, "android", "invalid-1")
    push._invalid.add("invalid-1")
    try:
        async with world.maker() as s:
            assert await push.prune(s) == 1
            await s.rollback()
        async with world.maker() as s, s.begin():
            assert await push.prune(s) == 1
        async with world.maker() as s:
            assert await push.prune(s) == 0
            assert (await s.scalars(select(PushDevice))).all() == []
        assert "invalid-1" not in push._invalid
    finally:
        push._invalid.discard("invalid-1")


async def test_replaced_allocations_are_audited(world: World) -> None:
    payment_id, _ = await _payment(world, submit=False)
    async with world.maker() as s, s.begin():
        s.add(Allocation(
            org_id=world.writer.org_id, payment_id=payment_id, kind="order",
            target_id=uuid.uuid4(), contract_id=None, amount=Decimal("1.00"),
        ))  # fmt: skip
    async with world.maker() as s, s.begin():
        await finance.update_payment(s, world.writer, payment_id, PaymentUpdate(allocations=[]))
    rows = await _audit(world, str(Allocation.__tablename__))
    assert [(r.action, r.user_id) for r in rows] == [
        ("insert", None), ("delete", world.writer.user_id)
    ]  # fmt: skip

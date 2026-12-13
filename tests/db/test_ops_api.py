from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import timedelta
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.app import create_app
from buildowl.core import ops
from buildowl.core.api import observe
from buildowl.core.api.deps import get_session
from buildowl.core.db import utcnow
from buildowl.core.models import Notification, Org, RequestError
from buildowl.core.modules import load_modules
from buildowl.core.seed import seed
from buildowl.core.storage import MemoryStore
from buildowl.core.users import create_user
from tests.db.fixtures import login

pytestmark = pytest.mark.db
PASSWORD = "uzun-ve-guclu-parola"


@pytest.fixture
async def org(session: AsyncSession, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Org:
    monkeypatch.setenv("BUILDOWL_BACKUP_PATH", str(tmp_path / "backups"))
    (tmp_path / "backups").mkdir()  # watched, but empty: backup_missing
    monkeypatch.setenv("BUILDOWL_STORAGE", "memory")
    load_modules()
    found = (await seed(session)).org
    for email, role in (("admin@example.com", "admin"), ("editor@example.com", "editor")):
        await create_user(session, found.id, email=email, display_name=role, password=PASSWORD,
                          org_roles=(role,))  # fmt: skip
    return found


RECORDED: list[tuple[str, int]] = []


@pytest.fixture
async def client(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[AsyncClient]:
    async def record(_app: object, method: str, path: str, status: int, rid: str) -> None:
        RECORDED.append((path, status))  # the real one commits in its own session

    RECORDED.clear()
    monkeypatch.setattr(observe, "_record", record)
    app = create_app(store=MemoryStore())

    @app.get("/api/v1/test-boom")
    async def boom() -> None:
        raise RuntimeError("boom")

    async def override() -> AsyncIterator[AsyncSession]:
        yield session
        await session.flush()

    app.dependency_overrides[get_session] = override
    async with AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="https://test"
    ) as c:
        yield c


async def test_health_and_request_id(client: AsyncClient) -> None:
    r = await client.get("/api/v1/health", headers={"X-Request-ID": "lb-42"})
    assert r.status_code == 200 and r.json()["status"] == "ok"
    assert r.headers["x-request-id"] == "lb-42"


async def test_status_for_admins_only(client: AsyncClient, org: Org) -> None:
    await login(client, "editor@example.com")
    assert (await client.get("/api/v1/admin/status")).status_code == 403
    await login(client, "admin@example.com")
    body = (await client.get("/api/v1/admin/status")).json()
    assert body["database_ok"] and body["storage_ok"]
    assert body["revision"] == body["head"]
    assert [f["code"] for f in body["findings"]] == ["backup_missing"]
    assert body["thresholds"]["backup_max_age_hours"] == "26"


async def test_errors_are_counted_and_alerts_sent_once(
    client: AsyncClient, session: AsyncSession, org: Org
) -> None:
    for _ in range(3):
        assert (await client.get("/api/v1/test-boom")).status_code == 500
    assert RECORDED == [("/api/v1/test-boom", 500)] * 3
    session.add_all(
        RequestError(at=utcnow(), method="GET", path="/x", status=500, request_id="t")
        for _ in range(21)
    )
    session.add(RequestError(at=utcnow() - timedelta(days=31), method="GET", path="/old",
                             status=500, request_id="t"))  # fmt: skip
    await session.flush()
    findings = await ops.check(session, MemoryStore(), notify=True)
    assert {f.code for f in findings} == {ops.Code.BACKUP_MISSING, ops.Code.ERRORS_HIGH}
    old = await session.scalar(
        select(func.count()).select_from(RequestError).where(RequestError.path == "/old")
    )
    assert old == 0  # pruned after 30 days
    notes = list(
        await session.scalars(select(Notification).where(Notification.kind == "ops.alert"))
    )
    assert len(notes) == 1  # the admin only (editor cannot read the system status)
    assert notes[0].params == {"codes": "backup_missing,errors_high", "count": 2}
    await ops.check(session, MemoryStore(), notify=True)  # same findings within a day: quiet
    assert (
        await session.scalar(
            select(func.count()).select_from(Notification).where(Notification.kind == "ops.alert")
        )
        == 1
    )


async def test_record_error_writes_a_row(session: AsyncSession) -> None:
    await ops.record_error(session, "POST", "/api/v1/x" * 40, 502, "rid")
    row = await session.scalar(select(RequestError).where(RequestError.request_id == "rid"))
    assert row is not None and row.status == 502 and len(row.path) == 200

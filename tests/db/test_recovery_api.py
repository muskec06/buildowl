"""Forgotten password, forced change and own settings (faz-19/02)."""

from __future__ import annotations

import re
from collections.abc import AsyncIterator, Iterator
from datetime import timedelta
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.app import create_app
from buildowl.core import mail, notifications
from buildowl.core.api.deps import get_session
from buildowl.core.auth import tokens
from buildowl.core.db import utcnow
from buildowl.core.models import AuditLog, User
from buildowl.core.modules import load_modules
from buildowl.core.seed import seed
from buildowl.core.users import create_user
from tests.fake_smtp import FakeSmtp

pytestmark = pytest.mark.db
AUTH = "/api/v1/auth"
OLD, NEW = "uzun-ve-guclu-parola", "yepyeni-uzun-parola"
EMAIL = "ayse@ornek.test"


@pytest.fixture
def smtp(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeSmtp]:
    monkeypatch.setenv("BUILDOWL_PUBLIC_URL", "https://buildowl.ornek.test")
    with FakeSmtp() as server:
        yield server
    notifications.unregister_channel(mail.EMAIL)


@pytest.fixture
async def user(session: AsyncSession) -> User:
    load_modules()
    org = (await seed(session)).org
    return await create_user(session, org.id, email=EMAIL, display_name="Örnek Ayşe",
                             password=OLD, org_roles=("viewer",))  # fmt: skip


@pytest.fixture
async def client(session: AsyncSession, smtp: FakeSmtp) -> AsyncIterator[AsyncClient]:
    app = create_app()
    mail.install(mail.SmtpSettings("127.0.0.1", smtp.port, "bildirim@ornek.test", tls="none"))

    async def override() -> AsyncIterator[AsyncSession]:
        yield session
        await session.commit()

    app.dependency_overrides[get_session] = override
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c:
        yield c


async def _login(client: AsyncClient, password: str) -> Any:
    return await client.post(f"{AUTH}/login", json={"email": EMAIL, "password": password})


async def _forgot(client: AsyncClient, smtp: FakeSmtp, email: str = EMAIL) -> int:
    r = await client.post(f"{AUTH}/password/forgot", json={"email": email})
    assert r.status_code == 204, r.text
    mail.wait()
    return len(smtp.messages)


async def test_link_sets_a_new_password_once(
    client: AsyncClient, session: AsyncSession, smtp: FakeSmtp, user: User
) -> None:
    assert (await client.get(f"{AUTH}/config")).json() == {"password_reset": True}
    assert await _forgot(client, smtp, " AYSE@ornek.test ") == 1
    to, message = smtp.messages[0]
    assert to == [EMAIL]
    body = message.get_content()
    link = re.search(r"https://buildowl\.ornek\.test/reset-password#(\S+)", body)
    assert link, body
    token = link[1]

    async def use(password: str, value: str = token) -> Any:
        return await client.post(
            f"{AUTH}/password/reset", json={"token": value, "new_password": password}
        )

    weak = await use("kisa")
    assert weak.status_code == 422 and weak.json()["detail"]["code"] == "weak_password"
    assert (await _login(client, OLD)).status_code == 200
    assert (await use(NEW)).status_code == 204
    assert (await client.get(f"{AUTH}/me")).status_code == 401  # the open session ended
    assert (await _login(client, NEW)).status_code == 200
    again = await use("ucuncu-uzun-parola")
    assert again.status_code == 400 and again.json()["detail"]["code"] == "invalid_reset_token"

    # A session token is no reset token, nor the other way round; an old link is refused.
    session_token = tokens.issue(user.id, user.org_id, user.token_version)
    assert (await use(NEW + "1", session_token)).status_code == 400
    old = tokens.issue(user.id, user.org_id, user.token_version, utcnow() - timedelta(hours=2),
                       kind="reset", ttl=tokens.RESET_TTL)  # fmt: skip
    assert (await use(NEW + "1", old)).status_code == 400
    fresh = tokens.issue(user.id, user.org_id, user.token_version, kind="reset")
    client.cookies.clear()
    r = await client.get(f"{AUTH}/me", headers={"Cookie": f"{tokens.COOKIE_NAME}={fresh}"})
    assert r.status_code == 401
    rows = list(await session.scalars(select(AuditLog).where(AuditLog.entity_id == str(user.id))))
    assert "password_reset" in {r.action for r in rows}
    assert "argon2" not in str([r.changes for r in rows])


async def test_nothing_tells_whether_an_account_exists(
    client: AsyncClient, session: AsyncSession, smtp: FakeSmtp, user: User
) -> None:
    assert await _forgot(client, smtp, "yok@ornek.test") == 0
    assert await _forgot(client, smtp) == 1
    assert await _forgot(client, smtp) == 1  # throttled, same answer
    user.reset_requested_at = utcnow() - timedelta(minutes=3)
    assert await _forgot(client, smtp) == 2
    user.reset_requested_at = None
    user.is_active = False
    assert await _forgot(client, smtp) == 2
    user.is_active, user.password_hash = True, None  # company account only
    assert await _forgot(client, smtp) == 2


async def test_off_without_a_public_address_or_mail(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch, user: User
) -> None:
    monkeypatch.delenv("BUILDOWL_PUBLIC_URL")
    assert (await client.get(f"{AUTH}/config")).json() == {"password_reset": False}
    r = await client.post(f"{AUTH}/password/forgot", json={"email": EMAIL})
    assert r.status_code == 404


async def test_given_password_must_be_replaced(
    client: AsyncClient, session: AsyncSession, user: User
) -> None:
    user.must_change_password = True
    await session.flush()
    assert (await _login(client, OLD)).json()["must_change_password"] is True
    blocked = await client.get("/api/v1/shell")
    assert blocked.status_code == 403
    assert blocked.json()["detail"]["code"] == "password_change_required"
    assert (await client.get(f"{AUTH}/me")).json()["must_change_password"] is True
    body = {"current_password": OLD, "new_password": OLD}
    same = await client.post(f"{AUTH}/password", json=body)
    assert same.json()["detail"]["code"] == "same_password"
    changed = await client.post(f"{AUTH}/password", json=body | {"new_password": NEW})
    assert changed.status_code == 204, changed.text
    assert (await client.get("/api/v1/shell")).status_code == 200


async def test_own_language(client: AsyncClient, user: User) -> None:
    await _login(client, OLD)
    assert (await client.patch(f"{AUTH}/me", json={"locale": "en"})).json()["locale"] == "en"
    assert (await client.get(f"{AUTH}/me")).json()["locale"] == "en"
    for bad in ({"locale": "de"}, {"locale": "en", "display_name": "x"}):
        assert (await client.patch(f"{AUTH}/me", json=bad)).status_code == 422

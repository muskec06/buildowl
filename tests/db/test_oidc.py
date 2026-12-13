from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.app import create_app
from buildowl.core.api.deps import get_session
from buildowl.core.auth import oidc
from buildowl.core.models import AuditLog, Org, User
from buildowl.core.modules import load_modules
from buildowl.core.seed import seed
from buildowl.core.users import create_user
from tests.fake_oidc import CLIENT_ID, CLIENT_SECRET, FakeProvider

pytestmark = pytest.mark.db
PASSWORD = "uzun-ve-guclu-parola"


@pytest.fixture
def idp(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeProvider]:
    provider = FakeProvider()
    env = {
        "BUILDOWL_OIDC_ISSUER": provider.issuer, "BUILDOWL_OIDC_CLIENT_ID": CLIENT_ID,
        "BUILDOWL_OIDC_CLIENT_SECRET": CLIENT_SECRET, "BUILDOWL_OIDC_LABEL": "Örnek Kimlik",
        "BUILDOWL_PUBLIC_URL": "https://buildowl.example.com",
    }  # fmt: skip
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(
        oidc, "client_factory", lambda: httpx.AsyncClient(transport=provider.transport())
    )
    oidc.clear_cache()
    yield provider
    oidc.clear_cache()


@pytest.fixture
async def org(session: AsyncSession) -> Org:
    load_modules()
    return (await seed(session)).org


@pytest.fixture
async def client(session: AsyncSession) -> AsyncIterator[AsyncClient]:
    app = create_app()

    async def override() -> AsyncIterator[AsyncSession]:
        yield session
        await session.flush()

    app.dependency_overrides[get_session] = override
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="https://buildowl.example.com"
    ) as c:
        yield c


async def _sign_in(client: AsyncClient, idp: FakeProvider, next_path: str = "/contract") -> Any:
    """start → (provider signs the user in) → callback; returns the callback response."""
    start = await client.get("/api/v1/auth/oidc/start", params={"next": next_path})
    assert start.status_code == 303
    target = urlparse(start.headers["location"])
    assert f"{target.scheme}://{target.netloc}" == idp.issuer
    query = {k: v[0] for k, v in parse_qs(target.query).items()}
    assert query["redirect_uri"] == "https://buildowl.example.com/api/v1/auth/oidc/callback"
    back = urlparse(idp.authorize(query))
    return await client.get(f"{back.path}?{back.query}")


async def _audit(session: AsyncSession) -> list[tuple[str, Any]]:
    rows = await session.execute(
        select(AuditLog.action, AuditLog.changes)
        .where(AuditLog.entity == "core_user")
        .order_by(AuditLog.id)
    )
    return [(a, c) for a, c in rows.all()]


async def test_config_is_public(client: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("BUILDOWL_OIDC_ISSUER", raising=False)
    assert (await client.get("/api/v1/auth/oidc/config")).json() == {
        "enabled": False, "label": None
    }  # fmt: skip
    assert (await client.get("/api/v1/auth/oidc/start")).status_code == 404


async def test_sign_in_existing_user(
    session: AsyncSession, org: Org, client: AsyncClient, idp: FakeProvider
) -> None:
    assert (await client.get("/api/v1/auth/oidc/config")).json() == {
        "enabled": True, "label": "Örnek Kimlik"
    }  # fmt: skip
    user = await create_user(
        session, org.id, email="Kullanici@Example.com", display_name="K", password=PASSWORD,
        org_roles=("viewer",),
    )  # fmt: skip
    done = await _sign_in(client, idp)
    assert (done.status_code, done.headers["location"]) == (303, "/contract")
    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 200 and me.json()["id"] == str(user.id)
    assert (await _audit(session))[-1] == ("login", {"method": "oidc"})


async def test_next_path_stays_on_site(
    session: AsyncSession, org: Org, client: AsyncClient, idp: FakeProvider
) -> None:
    await create_user(session, org.id, email=idp.email, display_name="K", password=PASSWORD)
    done = await _sign_in(client, idp, next_path="//evil.example.com/x")
    assert done.headers["location"] == "/"


@pytest.mark.parametrize(
    ("tamper", "code"),
    [
        ({"overrides": {"aud": "someone-else"}}, "oidc_token"),
        ({"overrides": {"iss": "https://other.example.com"}}, "oidc_token"),
        ({"overrides": {"nonce": "replayed"}}, "oidc_token"),
        ({"overrides": {"exp": 1}}, "oidc_token"),
        ({"foreign_key": True}, "oidc_token"),
        ({"email_verified": False}, "oidc_email"),
        ({"email": "yabanci@example.com"}, "oidc_unknown_user"),
    ],
)
async def test_refusals(
    session: AsyncSession, org: Org, client: AsyncClient, idp: FakeProvider,
    tamper: dict[str, Any], code: str,
) -> None:  # fmt: skip
    await create_user(session, org.id, email=idp.email, display_name="K", password=PASSWORD)
    for name, value in tamper.items():
        setattr(idp, name, value)
    done = await _sign_in(client, idp)
    assert (done.status_code, done.headers["location"]) == (303, f"/?sso_error={code}")
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_state_must_match_the_cookie(
    session: AsyncSession, org: Org, client: AsyncClient, idp: FakeProvider
) -> None:
    start = await client.get("/api/v1/auth/oidc/start")
    query = {k: v[0] for k, v in parse_qs(urlparse(start.headers["location"]).query).items()}
    back = urlparse(idp.authorize(query | {"state": "forged"}))
    done = await client.get(f"{back.path}?{back.query}")
    assert done.headers["location"] == "/?sso_error=oidc_state"
    denied = await client.get("/api/v1/auth/oidc/callback", params={"error": "access_denied"})
    assert denied.headers["location"] == "/?sso_error=oidc_denied"


async def test_domains_inactive_and_auto_create(
    session: AsyncSession, org: Org, client: AsyncClient, idp: FakeProvider,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # fmt: skip
    monkeypatch.setenv("BUILDOWL_OIDC_ALLOWED_DOMAINS", "ornek.com.tr")
    done = await _sign_in(client, idp)  # example.com is not allowed
    assert done.headers["location"] == "/?sso_error=oidc_domain"
    assert (await _audit(session))[-1] == (
        "login_failed", {"reason": "oidc_domain", "method": "oidc"}
    )  # fmt: skip

    idp.email = "yeni@ornek.com.tr"
    done = await _sign_in(client, idp)  # unknown and auto-create off
    assert done.headers["location"] == "/?sso_error=oidc_unknown_user"
    monkeypatch.setenv("BUILDOWL_OIDC_AUTO_CREATE", "1")
    done = await _sign_in(client, idp)
    assert done.headers["location"] == "/contract"
    created = await session.scalar(select(User).where(User.email == "yeni@ornek.com.tr"))
    assert created is not None and created.password_hash is None
    me = (await client.get("/api/v1/auth/me")).json()
    assert me["permissions"] == []  # no roles until an admin grants them

    created.is_active = False
    await session.flush()
    client.cookies.clear()
    done = await _sign_in(client, idp)
    assert done.headers["location"] == "/?sso_error=oidc_inactive"

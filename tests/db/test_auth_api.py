from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import date
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.app import create_app
from buildowl.core.api.deps import get_session
from buildowl.core.auth import totp
from buildowl.core.auth.provider import MAX_FAILED_LOGINS
from buildowl.core.context import NotFound, PermissionDenied
from buildowl.core.models import (
    AuditLog,
    Org,
    Party,
    Project,
    RecoveryCode,
    Role,
    RolePermission,
    User,
)
from buildowl.core.modules import load_modules, set_module_enabled
from buildowl.core.permissions import load_context
from buildowl.core.seed import seed
from buildowl.core.users import create_user
from buildowl.modules.contract import service
from buildowl.modules.contract.schemas import ContractCreate

pytestmark = pytest.mark.db
PASSWORD = "uzun-ve-guclu-parola"


@pytest.fixture
async def org(session: AsyncSession) -> tuple[Org, Project]:
    load_modules()
    result = await seed(session)
    return result.org, result.project


@pytest.fixture
async def client(session: AsyncSession) -> AsyncIterator[AsyncClient]:
    app = create_app()

    async def override() -> AsyncIterator[AsyncSession]:
        yield session
        await session.flush()

    app.dependency_overrides[get_session] = override
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c:
        yield c


async def _user(session: AsyncSession, org: Org, email: str = "a@example.com", **kw: Any) -> User:
    kw.setdefault("org_roles", ("admin",))
    return await create_user(
        session, org.id, email=email, display_name="A", password=PASSWORD, **kw
    )


async def _login(
    client: AsyncClient, email: str, password: str = PASSWORD, otp: str | None = None
) -> Any:
    return await client.post(
        "/api/v1/auth/login", json={"email": email, "password": password, "otp": otp}
    )


async def _actions(session: AsyncSession, user_id: uuid.UUID) -> list[str]:
    rows = await session.scalars(
        select(AuditLog.action)
        .where(AuditLog.entity == "core_user", AuditLog.entity_id == str(user_id))
        .order_by(AuditLog.id)
    )
    return list(rows)


async def test_login_me_logout(
    session: AsyncSession, org: tuple[Org, Project], client: AsyncClient
) -> None:
    user = await _user(session, org[0])
    r = await _login(client, "A@Example.com ")
    assert r.status_code == 200 and r.json()["email"] == "a@example.com"
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "secure" in cookie and "samesite=lax" in cookie
    me = (await client.get("/api/v1/auth/me")).json()
    assert {"contract.read", "core.amounts.read", "core.users.manage"} <= set(me["permissions"])
    assert (await client.post("/api/v1/auth/logout")).status_code == 204
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    assert (await _actions(session, user.id))[-2:] == ["login", "logout"]


async def test_failed_logins_lock_and_are_audited(
    session: AsyncSession, org: tuple[Org, Project], client: AsyncClient
) -> None:
    user = await _user(session, org[0])
    assert (await _login(client, "nobody@example.com")).json()["detail"]["code"] == (
        "invalid_credentials"
    )
    for _ in range(MAX_FAILED_LOGINS):
        r = await _login(client, user.email, "yanlis-parola-123")
        assert r.status_code == 401
    r = await _login(client, user.email)  # correct password, but locked
    assert r.status_code == 423 and r.json()["detail"]["code"] == "locked"
    assert (await _actions(session, user.id)).count("login_failed") == MAX_FAILED_LOGINS + 1
    secrets = await session.scalars(
        select(AuditLog.changes).where(AuditLog.entity_id == str(user.id))
    )
    assert all(c.get("password_hash") in (None, "***") for c in secrets)


async def test_totp_enrolment_and_login(
    session: AsyncSession, org: tuple[Org, Project], client: AsyncClient
) -> None:
    user = await _user(session, org[0])
    await _login(client, user.email)
    setup = (await client.post("/api/v1/auth/totp/setup")).json()
    bad = await client.post("/api/v1/auth/totp/confirm", json={"code": "000000"})
    assert bad.status_code == 400
    code = totp.current_code(setup["secret"])
    ok = await client.post("/api/v1/auth/totp/confirm", json={"code": code})
    assert len(set(ok.json()["codes"])) == 10
    assert (await client.get("/api/v1/auth/me")).json()["totp_enabled"] is True
    stored = await session.scalar(select(User.totp_secret).where(User.id == user.id))
    assert stored and setup["secret"] not in stored and totp.unseal(stored) == setup["secret"]
    await client.post("/api/v1/auth/logout")

    assert (await _login(client, user.email)).json()["detail"]["code"] == "totp_required"
    assert (await _login(client, user.email, otp="123")).json()["detail"]["code"] == "invalid_totp"
    assert (await _login(client, user.email, otp=code)).status_code == 200


async def test_recovery_codes(
    session: AsyncSession, org: tuple[Org, Project], client: AsyncClient
) -> None:
    user = await _user(session, org[0])
    await _login(client, user.email)
    setup = (await client.post("/api/v1/auth/totp/setup")).json()
    app = totp.current_code(setup["secret"])
    codes = (await client.post("/api/v1/auth/totp/confirm", json={"code": app})).json()["codes"]

    async def me() -> dict[str, Any]:
        return (await client.get("/api/v1/auth/me")).json()

    # Only digests are stored, and the audit log has not even those.
    stored = (await session.scalars(select(RecoveryCode.digest))).all()
    logged = await session.scalars(
        select(AuditLog.changes).where(AuditLog.entity == "core_recovery_code")
    )
    text = f"{stored} {[str(c) for c in logged]}"
    assert len(stored) == 10
    assert not any(c in text or c.replace("-", "") in text for c in codes)
    assert stored[0] not in text.split("] ", 1)[1]

    assert (await me())["recovery_codes_left"] == 10
    client.cookies.clear()
    typed = codes[0].upper().replace("-", " ")
    assert (await _login(client, user.email, otp=typed)).status_code == 200
    assert (await me())["recovery_codes_left"] == 9
    client.cookies.clear()
    again = await _login(client, user.email, otp=codes[0])  # once only
    assert again.json()["detail"]["code"] == "invalid_totp"

    assert (await _login(client, user.email, otp=codes[1])).status_code == 200
    url = "/api/v1/auth/totp/recovery-codes"
    wrong = await client.post(url, json={"password": "yanlis", "code": codes[2]})
    assert wrong.status_code == 401 and (await me())["recovery_codes_left"] == 8
    fresh = await client.post(url, json={"password": PASSWORD, "code": codes[2]})
    assert fresh.status_code == 200 and not set(fresh.json()["codes"]) & set(codes)
    assert (await me())["recovery_codes_left"] == 10

    # Lost phone: the last way in also turns two-step verification off, and the codes go.
    body = {"password": PASSWORD, "code": codes[3]}
    assert (await client.post("/api/v1/auth/totp/disable", json=body)).status_code == 401
    body["code"] = fresh.json()["codes"][0]
    assert (await client.post("/api/v1/auth/totp/disable", json=body)).status_code == 200
    assert (await session.scalars(select(RecoveryCode))).all() == []


async def test_logout_all_and_password_change_revoke_sessions(
    session: AsyncSession, org: tuple[Org, Project], client: AsyncClient
) -> None:
    user = await _user(session, org[0])
    await _login(client, user.email)
    old = dict(client.cookies)
    weak = await client.post(
        "/api/v1/auth/password", json={"current_password": PASSWORD, "new_password": "kisa"}
    )
    assert weak.status_code == 422
    r = await client.post(
        "/api/v1/auth/password",
        json={"current_password": PASSWORD, "new_password": "yeni-guclu-parola-1"},
    )
    assert r.status_code == 204
    assert (await client.get("/api/v1/auth/me")).status_code == 200  # new cookie
    client.cookies.clear()
    client.cookies.update(old)
    assert (await client.get("/api/v1/auth/me")).json()["detail"]["code"] == "invalid_session"

    await _login(client, user.email, "yeni-guclu-parola-1")
    await client.post("/api/v1/auth/logout-all")
    user.is_active = False
    await session.flush()
    assert (await _login(client, user.email, "yeni-guclu-parola-1")).status_code == 401


async def test_project_scope_org_isolation_and_masking(
    session: AsyncSession, org: tuple[Org, Project]
) -> None:
    the_org, project = org
    other_project = Project(org_id=the_org.id, code="P002", name="İkinci")
    party = Party(org_id=the_org.id, name="Taşeron")
    session.add_all([other_project, party])
    await session.flush()

    editor = await _user(session, the_org, "e@example.com", org_roles=(),
                         project_roles=((project.id, "editor"),))  # fmt: skip
    ctx = await load_context(session, editor)
    data = {"number": "1", "party_id": party.id, "amount": "1000.00"}
    contract = await service.create_contract(
        session, ctx, ContractCreate.model_validate(data | {"project_id": project.id})
    )
    with pytest.raises(PermissionDenied):
        await service.create_contract(
            session, ctx, ContractCreate.model_validate(data | {"project_id": other_project.id})
        )
    full = await service.contract_summary(session, ctx, contract.id, date(2026, 12, 9))
    assert full.current_amount is not None

    # a role with contract.read but no core.amounts.read sees masked amounts
    auditor = Role(org_id=the_org.id, code="auditor", name="Denetçi")
    session.add(auditor)
    await session.flush()
    session.add(RolePermission(role_id=auditor.id, permission="contract.read"))
    reader = await _user(session, the_org, "r@example.com", org_roles=("auditor",))
    masked = await service.contract_summary(
        session, await load_context(session, reader), contract.id, date(2026, 12, 9)
    )
    assert masked.current_amount is None and masked.total_payable is None
    assert masked.completion == full.completion

    stranger_org = Org(slug="baska", name="Başka")
    session.add(stranger_org)
    await session.flush()
    await seed(session, org_slug="baska")
    stranger = await _user(session, stranger_org, "s@example.com")
    with pytest.raises(NotFound):
        await service.contract_summary(
            session, await load_context(session, stranger), contract.id, date(2026, 12, 9)
        )

    # disabling a module removes its permissions from the context
    await set_module_enabled(session, the_org.id, "contract", False)
    assert "contract.read" not in (await load_context(session, reader)).org_permissions

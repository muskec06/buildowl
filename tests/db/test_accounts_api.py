"""User and project administration (faz-19/01)."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from buildowl.core import accounts
from buildowl.core.accounts import UserUpdate
from buildowl.core.auth import totp
from buildowl.core.auth.provider import MAX_FAILED_LOGINS, AuthError, Credentials, provider
from buildowl.core.auth.tokens import COOKIE_NAME
from buildowl.core.context import Conflict, PermissionDenied
from buildowl.core.db import make_engine
from buildowl.core.models import AuditLog, Org, Project, User
from buildowl.core.modules import load_modules
from buildowl.core.permissions import load_context
from buildowl.core.seed import seed
from buildowl.core.users import create_user
from tests.db.fixtures import login

pytestmark = pytest.mark.db
USERS = "/api/v1/admin/users"
PROJECTS = "/api/v1/admin/projects"
NEW = {"email": "yeni@example.com", "display_name": "Örnek Kişi", "password": "ilk-parola-uzun"}


def code(response: Any) -> str:
    return response.json()["detail"]["code"]


async def test_account_life(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    pid = str(actors["project"].id)
    await login(api, "admin@example.com")
    roles = (await api.get("/api/v1/admin/roles")).json()
    assert {"admin", "viewer", "pm"} <= {r["code"] for r in roles}

    body = NEW | {"project_roles": [{"project_id": pid, "role": "site"}]}
    made = await api.post(USERS, json=body, headers={"Idempotency-Key": "u-1"})
    assert made.status_code == 201, made.text
    user = made.json()
    assert user["roles"] == [] and user["project_roles"] == body["project_roles"]
    assert (await api.post(USERS, json=body, headers={"Idempotency-Key": "u-1"})).json() == user
    assert code(await api.post(USERS, json=NEW | {"email": "YENI@example.com"})) == (
        "duplicate_email"
    )
    weak = await api.post(USERS, json=NEW | {"email": "b@example.com", "password": "kisa"})
    assert weak.status_code == 422 and code(weak) == "weak_password"
    for bad in ({"email": "yok"}, {"email": "a@b\r\nBcc: x@y.z"}, {"display_name": "a\nb"},
                {"is_active": False}):  # fmt: skip
        assert (await api.post(USERS, json=NEW | bad)).status_code == 422, bad
    unknown = await api.post(USERS, json=NEW | {"email": "c@example.com", "roles": ["yok"]})
    assert code(unknown) == "invalid_reference"

    one = f"{USERS}/{user['id']}"
    changed = await api.patch(one, json={"roles": ["viewer", "finance"], "project_roles": [],
                                         "display_name": "Örnek Yeni"})  # fmt: skip
    assert changed.json()["roles"] == ["finance", "viewer"]
    assert changed.json()["project_roles"] == [] and changed.json()["email"] == NEW["email"]
    again = await api.patch(one, json={"roles": ["viewer"]})
    assert again.json()["roles"] == ["viewer"]
    listed = {u["email"]: u for u in (await api.get(USERS)).json()}
    assert listed[NEW["email"]]["display_name"] == "Örnek Yeni"

    # Closing the account ends its session, and opening it again does not revive it.
    await login(api, NEW["email"], NEW["password"])
    old = api.cookies.get(COOKIE_NAME)
    await login(api, "admin@example.com")
    assert (await api.patch(one, json={"is_active": False})).json()["is_active"] is False
    with pytest.raises(AuthError):
        await provider.authenticate(session, Credentials(NEW["email"], NEW["password"]))
    assert (await api.patch(one, json={"is_active": True})).json()["is_active"] is True
    api.cookies.clear()
    stale = await api.get("/api/v1/auth/me", headers={"Cookie": f"{COOKIE_NAME}={old}"})
    assert stale.status_code == 401

    # A new password from the administrator, never written to the audit log.
    await login(api, "admin@example.com")
    assert (await api.post(f"{one}/password", json={"password": "kisa"})).status_code == 422
    done = await api.post(f"{one}/password", json={"password": "ikinci-parola-uzun"})
    assert done.status_code == 204, done.text
    await login(api, NEW["email"], "ikinci-parola-uzun")
    rows = list(await session.scalars(select(AuditLog).where(AuditLog.entity_id == user["id"])))
    assert "password_reset" in {r.action for r in rows}
    text = json.dumps([r.changes for r in rows])
    assert "argon2" not in text and "parola" not in text


async def test_totp_reset_and_unlock(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    target = await session.scalar(select(User).where(User.email == "pm@example.com"))
    assert target is not None
    target.totp_secret, target.totp_enabled = totp.seal("JBSWY3DPEHPK3PXP"), True
    await session.flush()
    for _ in range(MAX_FAILED_LOGINS):
        with pytest.raises(AuthError):
            await provider.authenticate(session, Credentials(target.email, "yanlis"))
    await login(api, "admin@example.com")
    row = next(u for u in (await api.get(USERS)).json() if u["id"] == str(target.id))
    assert row["locked"] and row["totp_enabled"]
    assert (await api.post(f"{USERS}/{target.id}/unlock")).json()["locked"] is False
    assert (await api.post(f"{USERS}/{target.id}/totp-reset")).json()["totp_enabled"] is False
    await login(api, target.email)


async def test_who_may_and_own_access(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    admin = actors["admin"]
    me = f"{USERS}/{admin.user_id}"
    other_org = Org(slug="other", name="Örnek diğer")
    session.add(other_org)
    await session.flush()
    foreign = await create_user(session, other_org.id, email="f@example.com", display_name="F",
                                password="uzun-ve-guclu-parola")  # fmt: skip
    foreign_project = Project(org_id=other_org.id, code="F1", name="Örnek yabancı")
    session.add(foreign_project)
    await session.flush()

    await login(api, "admin@example.com")
    assert foreign.email not in {u["email"] for u in (await api.get(USERS)).json()}
    for call in (
        api.patch(f"{USERS}/{foreign.id}", json={"display_name": "x"}),
        api.post(f"{USERS}/{foreign.id}/password", json={"password": "uzun-ve-guclu-parola"}),
        api.post(f"{USERS}/{foreign.id}/unlock"),
        api.patch(f"{PROJECTS}/{foreign_project.id}", json={"name": "x"}),
    ):
        assert (await call).status_code == 404
    body = NEW | {"project_roles": [{"project_id": str(foreign_project.id), "role": "site"}]}
    assert code(await api.post(USERS, json=body)) == "invalid_reference"

    for own in ({"is_active": False}, {"roles": ["viewer"]}, {"roles": []}):
        assert code(await api.patch(me, json=own)) == "own_access", own
    assert code(await api.post(f"{me}/totp-reset")) == "own_access"
    assert (await api.patch(me, json={"roles": ["admin", "finance"]})).status_code == 200

    await login(api, "editor@example.com")
    for path in (USERS, "/api/v1/admin/roles", PROJECTS):
        assert (await api.get(path)).status_code == 403, path
    assert (await api.post(USERS, json=NEW)).status_code == 403
    assert (await api.post(PROJECTS, json={"code": "X", "name": "x"})).status_code == 403
    with pytest.raises(PermissionDenied):
        await accounts.set_password(session, actors["editor"], admin.user_id, "uzun-parola-1")


async def test_projects(api: AsyncClient, session: AsyncSession, actors: dict[str, Any]) -> None:
    await login(api, "admin@example.com")
    made = await api.post(PROJECTS, json={"code": "P900", "name": "Örnek yeni proje"})
    assert made.status_code == 201, made.text
    one = f"{PROJECTS}/{made.json()['id']}"
    assert code(await api.post(PROJECTS, json={"code": "p900", "name": "x"})) == "duplicate_code"
    assert code(await api.patch(one, json={"code": "P001"})) == "duplicate_code"

    async def shown() -> set[str]:
        return {p["code"] for p in (await api.get("/api/v1/shell")).json()["projects"]}

    assert "P900" in await shown()
    closed = await api.patch(one, json={"is_active": False, "name": "Örnek biten proje"})
    assert closed.json()["name"] == "Örnek biten proje" and "P900" not in await shown()
    assert "P900" in {p["code"] for p in (await api.get(PROJECTS)).json()}
    audit = await session.scalars(
        select(AuditLog.action).where(AuditLog.entity_id == made.json()["id"])
    )
    assert set(audit) == {"insert", "update"}


async def test_two_admins_cannot_remove_each_other(committed_url: str) -> None:
    load_modules()
    engine = make_engine(committed_url)
    maker = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with maker() as s, s.begin():
            org = (await seed(s)).org
            pair = [
                await create_user(s, org.id, email=f"{n}@example.com", display_name=n,
                                  password="uzun-ve-guclu-parola", org_roles=("admin",))
                for n in ("a", "b")
            ]  # fmt: skip
            contexts = [await load_context(s, u) for u in pair]

        async def drop(actor: int) -> bool:
            async with maker() as s:
                try:
                    async with s.begin():
                        await accounts.update_account(
                            s, contexts[actor], pair[1 - actor].id, UserUpdate(is_active=False)
                        )
                except Conflict as exc:
                    assert exc.code == "last_admin"
                    return False
                return True

        assert sorted(await asyncio.gather(drop(0), drop(1))) == [False, True]
    finally:
        await engine.dispose()

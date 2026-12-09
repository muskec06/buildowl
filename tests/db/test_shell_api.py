from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.models import Project
from buildowl.core.users import create_user
from tests.db.fixtures import login

pytestmark = pytest.mark.db


async def test_shell_menu_and_projects(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    project = actors["project"]
    other = Project(org_id=project.org_id, code="P999", name="Diğer proje")
    session.add(other)
    await session.flush()

    await login(api, "admin@example.com")
    shell = (await api.get("/api/v1/shell")).json()
    assert [m["path"] for m in shell["menu"]] == ["/contract", "/contract/claims"]
    assert {p["code"] for p in shell["projects"]} == {project.code, "P999"}
    assert {"contract.claim", "contract.contract"} <= {t["code"] for t in shell["document_types"]}
    assert "core.users.manage" in shell["permissions"]
    paths = {t["code"]: t["web_path"] for t in shell["document_types"]}
    assert paths["contract.claim"] == "/contract/claims/{entity_id}"
    assert "core.users.manage" in shell["projects"][0]["permissions"]

    await login(api, "pm@example.com")  # project role only
    shell = (await api.get("/api/v1/shell")).json()
    assert [p["code"] for p in shell["projects"]] == [project.code]
    assert shell["permissions"] == []
    assert "contract.claim.approve" in shell["projects"][0]["permissions"]
    assert [m["path"] for m in shell["menu"]] == ["/contract", "/contract/claims"]

    await create_user(session, project.org_id, email="site@example.com", display_name="S",
                      password="uzun-ve-guclu-parola", org_roles=("site",))  # fmt: skip
    await login(api, "site@example.com")
    assert (await api.get("/api/v1/shell")).json()["menu"] == []

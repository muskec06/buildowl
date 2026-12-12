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
    assert [m["path"] for m in shell["menu"]] == [
        "/contract", "/contract/claims", "/finance", "/finance/cheques", "/procurement",
        "/procurement/orders", "/cost", "/cost/expenses", "/supplier", "/site/photos",
        "/site/reports", "/site/progress", "/site/punch", "/schedule",
    ]  # fmt: skip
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
    menu = (await api.get("/api/v1/shell")).json()["menu"]
    # site staff ask for material, receive goods, upload photos and write daily reports
    assert [m["path"] for m in menu] == [
        "/procurement", "/procurement/orders", "/site/photos", "/site/reports",
        "/site/progress", "/site/punch", "/schedule",
    ]  # fmt: skip


async def test_shell_widgets_role_default(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    project = actors["project"]
    await login(api, "admin@example.com")
    widgets = (await api.get("/api/v1/shell")).json()["widgets"]
    assert [w["key"] for w in widgets] == [
        "contract.totals",
        "contract.monthly",
        "contract.by_unit",
        "contract.warnings",
        "finance.cashflow",
        "cost.summary",
        "schedule.curve",
        "site.progress",
        "procurement.open_orders",
    ]
    assert all(w["default"] for w in widgets)
    assert widgets[0]["size"] == "full" and widgets[1]["size"] == "half"

    await create_user(session, project.org_id, email="viewer@example.com", display_name="V",
                      password="uzun-ve-guclu-parola", org_roles=("viewer",))  # fmt: skip
    await login(api, "viewer@example.com")
    widgets = (await api.get("/api/v1/shell")).json()["widgets"]
    defaults = {w["key"]: w["default"] for w in widgets}
    assert defaults["contract.totals"] and not defaults["contract.warnings"]
    assert not defaults["finance.cashflow"]  # finance/admin by default

    await create_user(session, project.org_id, email="site2@example.com", display_name="S",
                      password="uzun-ve-guclu-parola", org_roles=("site",))  # fmt: skip
    await login(api, "site2@example.com")
    site_widgets = (await api.get("/api/v1/shell")).json()["widgets"]
    assert [w["key"] for w in site_widgets] == [
        "schedule.curve", "site.progress", "procurement.open_orders",
    ]  # fmt: skip

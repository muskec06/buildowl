"""The projects screen shows the same figures as the modules' own screens."""

from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl import demo
from buildowl.core.orgtime import local_today
from buildowl.core.storage import MemoryStore
from buildowl.core.users import create_user
from tests.db.fixtures import login
from tests.db.test_demo import _empty_org  # pyright: ignore[reportPrivateUsage]

pytestmark = pytest.mark.db


async def test_same_figures_as_the_modules(session: AsyncSession, api: AsyncClient) -> None:
    org, project = await _empty_org(session)
    await demo.load(session, MemoryStore(), org, await local_today(session, org.id))
    await create_user(session, org.id, email="all@example.invalid", display_name="Örnek",
                      password="uzun-ve-guclu-parola", org_roles=("admin",))  # fmt: skip
    await login(api, "all@example.invalid")

    async def get(path: str) -> Any:
        got = await api.get(f"/api/v1/{path}", params={"project_id": str(project.id)})
        assert got.status_code == 200, got.text
        return got.json()

    contract, warned = await get("contract/summary"), await get("contract/warnings")
    cost, curve = await get("cost/summary"), await get("schedule/curve")
    metrics = await get(f"shell/projects/{project.id}/overview")
    assert {m["key"]: m["value"] for m in metrics} == {
        "contract.overview.amount": contract["totals"]["current_amount"],
        "contract.overview.claimed": contract["totals"]["total_gross"],
        "contract.overview.debt": contract["totals"]["remaining_debt"],
        "contract.overview.warnings": len(warned["contracts"]),
        "cost.figure.budget": cost["totals"]["budget"],
        "cost.figure.forecast": cost["totals"]["forecast"],
        "cost.figure.variance": cost["totals"]["variance"],
        "schedule.overview.planned": curve["planned_now"],
        "schedule.overview.actual": curve["actual_now"],
    }

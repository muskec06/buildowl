from __future__ import annotations

from datetime import date
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl import demo
from buildowl.core.models import Document, Org, Party, Project
from buildowl.core.modules import load_modules
from buildowl.core.orgtime import local_today
from buildowl.core.seed import seed
from buildowl.core.storage import MemoryStore
from buildowl.core.users import create_user
from tests.db.fixtures import login

pytestmark = pytest.mark.db
# The short months and the year's edges: demo dates are counted back and forward from today.
DAYS = (date(2026, 12, 22), date(2027, 1, 1), date(2028, 2, 29), date(2027, 3, 31))


async def _empty_org(session: AsyncSession) -> tuple[Org, Project]:
    load_modules()
    made = await seed(session)
    return made.org, made.project


@pytest.mark.parametrize("today", DAYS, ids=str)
async def test_loads_on_any_day(session: AsyncSession, today: date) -> None:
    org, project = await _empty_org(session)
    loaded = await demo.load(session, MemoryStore(), org, today)
    assert loaded.id == project.id
    statuses = dict((await session.execute(
        select(Document.status, func.count()).where(Document.org_id == org.id)
        .group_by(Document.status))).all())  # fmt: skip
    assert statuses["approved"] > 30 and statuses["pending"] >= 6 and statuses["draft"] >= 1


async def test_refuses_an_organization_with_records(session: AsyncSession) -> None:
    org, _ = await _empty_org(session)
    party = Party(org_id=org.id, name="Örnek Firma")
    session.add(party)
    await session.flush()
    with pytest.raises(demo.NotEmpty, match="core_party"):
        await demo.load(session, MemoryStore(), org, DAYS[0])
    await session.delete(party)
    second = Project(org_id=org.id, code="P002", name="Örnek İkinci")
    session.add(second)
    await session.flush()
    with pytest.raises(demo.NotEmpty, match="2 projects"):
        await demo.load(session, MemoryStore(), org, DAYS[0])
    await session.delete(second)
    await session.flush()
    await demo.load(session, MemoryStore(), org, DAYS[0])
    with pytest.raises(demo.NotEmpty):  # its own records count too
        await demo.load(session, MemoryStore(), org, DAYS[0])


def _filled(data: Any) -> bool:
    """Has rows: a list, a page of `items`, or an object with any non-empty list in it."""
    if isinstance(data, list):
        return bool(data)  # pyright: ignore[reportUnknownArgumentType]
    return any(isinstance(v, list) and v for v in data.values())


async def test_every_screen_has_records(session: AsyncSession, api: AsyncClient) -> None:
    org, project = await _empty_org(session)
    await demo.load(session, MemoryStore(), org, await local_today(session, org.id))
    user = await create_user(session, org.id, email="demo@example.invalid", display_name="Örnek",
                             password="uzun-ve-guclu-parola", org_roles=("admin",))  # fmt: skip
    await login(api, user.email)
    paths = (
        f"shell/projects/{project.id}/overview", "approvals/pending", "admin/audit",
        "parties", "cost-codes",
        "contract/contracts", "contract/claims", "contract/summary", "contract/summary/monthly",
        "contract/warnings", "cost/budgets", "cost/budget", "cost/expenses", "cost/summary",
        "finance/payments", "finance/cheques", "finance/cash-flow", "procurement/requests",
        "procurement/orders", "procurement/open-orders", "schedule/plan", "schedule/curve",
        "site/photos", "site/reports", "site/progress", "site/punch", "supplier/suppliers",
        "supplier/categories",
    )  # fmt: skip
    for path in paths:
        got = await api.get(f"/api/v1/{path}", params={"project_id": str(project.id)})
        assert got.status_code == 200, (path, got.text)
        assert _filled(got.json()), path

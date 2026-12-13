"""Assistant tools of finance, cost, procurement, site and schedule (D-133): the same figures as
the screens, the caller's project scope and amount mask, descriptions in both languages."""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import PermissionDenied, ServiceContext
from buildowl.core.i18n import catalog
from buildowl.core.models import Project
from buildowl.core.modules import load_modules
from buildowl.core.registry import registry
from buildowl.modules.assistant import service
from buildowl.modules.assistant.service import Settings

pytestmark = pytest.mark.db
READ = frozenset({
    "assistant.use", "contract.read", "finance.read", "cost.read", "procurement.read",
    "site.read", "schedule.read",
})  # fmt: skip
TOOLS = ["cost.project_cost", "finance.cash_flow", "procurement.open_orders", "schedule.delays",
         "site.progress"]  # fmt: skip


def _ctx(env: dict[str, Any], perms: frozenset[str]) -> ServiceContext:
    return ServiceContext(env["org"].id, uuid.uuid4(), org_permissions=perms)


async def _run(session: AsyncSession, ctx: ServiceContext, name: str, pid: uuid.UUID) -> Any:
    args: dict[str, Any] = {"project_id": str(pid)}
    if name == "schedule.delays":
        args["today"] = "2026-12-13"
    return (await service.run_tool(session, ctx, name, args, settings=Settings())).data


def test_every_tool_is_described_in_both_languages() -> None:
    load_modules()
    tools = [t for m in registry.modules.values() for t in m.assistant_tools]
    assert len(tools) >= 8
    for tool in tools:
        for locale in ("tr", "en"):
            assert tool.description_key in catalog(locale), (tool.name, locale)
        assert tool.web_path.startswith("/")


async def test_tools_answer_with_the_screen_figures(
    session: AsyncSession, env: dict[str, Any]
) -> None:
    ctx = _ctx(env, READ | {"core.amounts.read"})
    names = {t["name"]: t for t in await service.available_tools(session, ctx)}
    assert set(TOOLS) <= set(names)
    assert names["procurement.open_orders"]["web_path"] == "/procurement/orders"
    pid = env["project"].id

    flow = await _run(session, ctx, "finance.cash_flow", pid)
    assert flow["open_debt"] == "103552.00"  # the approved claim, nothing paid yet
    orders = await _run(session, ctx, "procurement.open_orders", pid)
    assert (orders["count"], orders["items"]) == (0, [])
    cost = await _run(session, ctx, "cost.project_cost", pid)
    assert cost["totals"]["actual"] == "100000.00"  # the claim is the actual cost (VAT excl.)
    progress = await _run(session, ctx, "site.progress", pid)
    assert progress["items"] == []
    delays = await _run(session, ctx, "schedule.delays", pid)
    assert (delays["activities"], delays["today"]) == ([], "2026-12-13")

    hidden = await _run(session, _ctx(env, READ), "finance.cash_flow", pid)
    assert hidden["open_debt"] is None  # amounts masked without core.amounts.read


async def test_tools_keep_to_the_callers_projects(
    session: AsyncSession, env: dict[str, Any]
) -> None:
    other = Project(org_id=env["org"].id, code="P2", name="Örnek Proje 2")
    session.add(other)
    await session.flush()
    scoped = ServiceContext(env["org"].id, uuid.uuid4(), project_permissions={other.id: READ})
    for name in TOOLS:
        with pytest.raises(PermissionDenied):
            await _run(session, scoped, name, env["project"].id)

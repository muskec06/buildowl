from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import NotFound, ServiceContext
from buildowl.core.models import Project
from buildowl.core.registry import AssistantTool, Manifest, ManifestError, Permission
from buildowl.core.tools import call_tool, describe_tools
from buildowl.core.users import create_user
from buildowl.modules.contract import service
from buildowl.modules.contract.schemas import ClaimCreate, ContractCreate
from buildowl.modules.contract.tests.test_xlsx_import import TODAY, V2
from buildowl.modules.contract.xlsx_import import import_workbook
from tests.db.fixtures import login

pytestmark = pytest.mark.db
D = Decimal
GOLDEN = {
    "total_gross": D("54720227.30"),
    "total_retention": D("2739983.15"),
    "total_overhead": D("273601.13"),
    "total_stamp": D("518747.75"),
    "remaining_barter": D("42293723.02"),
    "total_payable": D("48733132.59"),
}


async def test_golden_totals_from_tool_and_api(
    session: AsyncSession, actors: dict[str, Any], api: AsyncClient
) -> None:
    admin: ServiceContext = actors["admin"]
    project = actors["project"]
    project = Project(org_id=project.org_id, code="V2", name="Altın test projesi")
    session.add(project)
    await session.flush()
    report = await import_workbook(session, admin, V2, project.id, TODAY, approve=True)
    assert report.ok, report.lines()

    args = {"project_id": str(project.id), "today": TODAY.isoformat()}
    out = await call_tool(session, admin, "contract.project_summary", args)
    totals = out.model_dump()["totals"]
    assert {k: totals[k] for k in GOLDEN} == GOLDEN

    await login(api, "admin@example.com")
    body = (await api.get("/api/v1/contract/summary", params=args)).json()
    assert {k: D(body["totals"][k]) for k in GOLDEN} == GOLDEN
    assert sum(D(g["total_gross"]) for g in body["groups"]) == GOLDEN["total_gross"]
    months = (
        await api.get("/api/v1/contract/summary/monthly", params={"project_id": str(project.id)})
    ).json()
    assert sum(D(m["gross"]) for m in months["months"]) == GOLDEN["total_gross"]


async def test_basis_groups_warnings_masking(
    session: AsyncSession, actors: dict[str, Any], api: AsyncClient
) -> None:
    editor, project = actors["editor"], actors["project"]
    late = await service.create_contract(
        session, editor,
        ContractCreate(project_id=project.id, number="L", party_id=actors["contract"].party_id,
                       amount=D("100.00"), end_date=date(2026, 1, 31)),
    )  # fmt: skip
    claim = ClaimCreate(period_end=date(2025, 12, 31), gross=D("50.00"))
    await service.record_claim(session, editor, late.id, claim)
    pid = str(project.id)

    await login(api, "editor@example.com")
    approved = (await api.get("/api/v1/contract/summary", params={"project_id": pid})).json()
    assert approved["totals"]["contracts"] == 0  # nothing approved yet
    every = (await api.get("/api/v1/contract/summary",
                           params={"project_id": pid, "basis": "all", "group_by": "contract",
                                   "today": "2026-12-09"})).json()  # fmt: skip
    assert every["totals"]["contracts"] == 2 and every["totals"]["overdue"] == 1
    assert [g["label"] for g in every["groups"]] == ["1", "L"]
    assert every["totals"]["total_gross"] == "50.00"
    params = {"project_id": pid, "basis": "all", "group_by": "party"}
    by_party = (await api.get("/api/v1/contract/summary", params=params)).json()
    assert [g["label"] for g in by_party["groups"]] == ["Taşeron"]
    params = {"project_id": pid, "basis": "all", "today": "2026-12-09"}
    found = (await api.get("/api/v1/contract/warnings", params=params)).json()
    assert [(w["number"], w["codes"]) for w in found["contracts"]] == [("L", ["duration_overdue"])]
    monthly = (await api.get("/api/v1/contract/summary/monthly",
                             params={"project_id": pid, "basis": "all"})).json()  # fmt: skip
    assert [(m["month"], m["gross"]) for m in monthly["months"]] == [("2025-12", "50.00")]

    # site role: sees nothing of contracts; a reader without amounts sees masked totals
    await create_user(session, project.org_id, email="s@example.com", display_name="S",
                      password="uzun-ve-guclu-parola", org_roles=("site",))  # fmt: skip
    await login(api, "s@example.com")
    denied = await api.get("/api/v1/contract/summary", params={"project_id": pid})
    assert denied.status_code == 403
    site_ctx = ServiceContext(project.org_id, None, frozenset({"contract.read"}))
    assert [t["name"] for t in await describe_tools(session, site_ctx)] == [
        "contract.claim_explain", "contract.claims", "contract.monthly_flow",
        "contract.project_summary", "contract.warnings",
    ]  # fmt: skip
    masked = await call_tool(session, site_ctx, "contract.project_summary",
                             {"project_id": pid, "basis": "all"})  # fmt: skip
    assert masked.model_dump()["totals"]["total_gross"] is None
    assert await describe_tools(session, ServiceContext(project.org_id)) == []
    with pytest.raises(NotFound):
        await call_tool(session, ServiceContext(project.org_id), "contract.warnings", {})


def test_tool_needs_models() -> None:
    bad = Manifest(
        "demo", "1", "demo", permissions=(Permission("demo.read"),),
        assistant_tools=(AssistantTool("demo.x", "demo.x", "demo.read", "m:f"),),
    )  # fmt: skip
    with pytest.raises(ManifestError):
        bad.validate()

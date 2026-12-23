from __future__ import annotations

from decimal import Decimal
from io import BytesIO
from typing import Any

import pytest
from httpx import AsyncClient
from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.models import AuditLog, CostCode
from buildowl.core.modules import set_module_enabled
from buildowl.core.users import create_user
from tests.db.fixtures import login

pytestmark = pytest.mark.db
URL = "/api/v1/cost"


async def _codes(session: AsyncSession, actors: dict[str, Any]) -> dict[str, str]:
    """A small tree: K (root) → K.1, K.2."""
    org_id = actors["project"].org_id
    root = CostCode(org_id=org_id, code="K", name="Örnek kaba inşaat")
    session.add(root)
    await session.flush()
    kids = [CostCode(org_id=org_id, parent_id=root.id, code=f"K.{n}", name=f"Örnek {n}",
                     sort_order=n) for n in (1, 2)]  # fmt: skip
    session.add_all(kids)
    await session.flush()
    return {"project": str(actors["project"].id), "root": str(root.id),
            "k1": str(kids[0].id), "k2": str(kids[1].id)}  # fmt: skip


def _budget(refs: dict[str, str], *amounts: str, revision_of: str | None = None) -> dict[str, Any]:
    codes = [refs["k1"], refs["k2"]]
    return {
        "project_id": refs["project"], "revision_of": revision_of, "description": "Örnek bütçe",
        "lines": [{"cost_code_id": c, "amount": a} for c, a in zip(codes, amounts, strict=False)],
    }  # fmt: skip


async def _approve(api: AsyncClient, budget_id: str) -> dict[str, Any]:
    await login(api, "editor@example.com")
    doc = (await api.post(f"{URL}/budgets/{budget_id}/submit")).json()
    assert doc["status"] == "pending" and doc["number"].startswith("BTC-"), doc
    await login(api, "admin@example.com")
    approved = await api.post(f"/api/v1/documents/{doc['id']}/approve", json={})
    assert approved.json()["status"] == "approved", approved.text
    return approved.json()


async def test_budget_revision_flow(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    refs = await _codes(session, actors)
    await login(api, "editor@example.com")
    assert (await api.get(f"{URL}/budget", params={"project_id": refs["project"]})).json() is None
    created = await api.post(f"{URL}/budgets", json=_budget(refs, "1000.10", "200"))
    assert created.status_code == 201, created.text
    first = created.json()
    assert first["budget"]["total"] == "1200.10"
    rolled = {r["cost_code_id"]: (r["own"], r["total"]) for r in first["rollup"]}
    assert rolled[refs["root"]] == ("0.00", "1200.10")
    assert rolled[refs["k1"]] == ("1000.10", "1000.10")

    # one open budget per project
    again = await api.post(f"{URL}/budgets", json=_budget(refs, "1"))
    assert again.json()["detail"]["code"] == "budget_in_progress"
    bid = first["budget"]["id"]
    patched = await api.patch(f"{URL}/budgets/{bid}", json={"lines": _budget(refs, "500")["lines"]})
    assert patched.json()["budget"]["total"] == "500.00"
    await _approve(api, bid)

    # approved budget is fixed; a revision must name the current budget
    await login(api, "editor@example.com")
    fixed = await api.patch(f"{URL}/budgets/{bid}", json={"description": "x"})
    assert fixed.status_code == 409
    stale = await api.post(f"{URL}/budgets", json=_budget(refs, "600", "50"))
    assert stale.json()["detail"]["code"] == "stale_revision"
    rev = await api.post(f"{URL}/budgets", json=_budget(refs, "600", "50", revision_of=bid))
    assert rev.status_code == 201, rev.text
    rid = rev.json()["budget"]["id"]
    current = (await api.get(f"{URL}/budget", params={"project_id": refs["project"]})).json()
    assert current["budget"]["id"] == bid  # revision not approved yet
    await _approve(api, rid)
    current = (await api.get(f"{URL}/budget", params={"project_id": refs["project"]})).json()
    assert current["budget"]["id"] == rid and current["budget"]["total"] == "650.00"
    listed = (await api.get(f"{URL}/budgets", params={"project_id": refs["project"]})).json()
    assert [b["id"] for b in listed] == [rid, bid]

    audit = await session.scalars(select(AuditLog.entity).where(AuditLog.action == "insert"))
    inserted = list(audit)
    assert inserted.count("cost_budget") == 2 and inserted.count("cost_budget_line") == 5
    deleted = await session.scalars(select(AuditLog.entity).where(AuditLog.action == "delete"))
    assert list(deleted) == ["cost_budget_line", "cost_budget_line"]


async def test_budget_rules(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    refs = await _codes(session, actors)
    await login(api, "editor@example.com")
    floats = _budget(refs, "1")
    floats["lines"][0]["amount"] = 1.5
    assert (await api.post(f"{URL}/budgets", json=floats)).status_code == 422
    cents = _budget(refs, "1.005")
    assert (await api.post(f"{URL}/budgets", json=cents)).status_code == 422
    twice = _budget(refs, "1") | {"lines": [{"cost_code_id": refs["k1"], "amount": "1"}] * 2}
    assert (await api.post(f"{URL}/budgets", json=twice)).json()["detail"]["code"] == (
        "duplicate_cost_code"
    )
    foreign = _budget(refs, "1") | {"lines": [{"cost_code_id": refs["project"], "amount": "1"}]}
    assert (await api.post(f"{URL}/budgets", json=foreign)).json()["detail"]["code"] == (
        "invalid_reference"
    )

    # site staff see no cost figures at all
    await create_user(
        session, actors["project"].org_id, email="site@example.com", display_name="site",
        password="uzun-ve-guclu-parola", org_roles=("site",),
    )  # fmt: skip
    await login(api, "site@example.com")
    denied = await api.get(f"{URL}/budget", params={"project_id": refs["project"]})
    assert denied.status_code == 403
    assert (await api.post(f"{URL}/budgets", json=_budget(refs, "1"))).status_code == 403


async def test_endpoints_off_with_module(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    await set_module_enabled(session, actors["project"].org_id, "cost", False)
    await login(api, "admin@example.com")
    assert (await api.get(f"{URL}/budgets")).status_code == 404


async def test_summary_endpoint(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    refs = await _codes(session, actors)
    await login(api, "editor@example.com")
    bid = (await api.post(f"{URL}/budgets", json=_budget(refs, "100", "50.5"))).json()
    await _approve(api, bid["budget"]["id"])
    await login(api, "editor@example.com")
    got = (await api.get(f"{URL}/summary", params={"project_id": refs["project"]})).json()
    assert [r["code"] for r in got["rows"]] == ["K", "K.1", "K.2"]
    root = got["rows"][0]
    assert (root["parent_id"], root["own"]["budget"], root["total"]["budget"]) == (
        None, "0.00", "150.50"
    )  # fmt: skip
    assert got["totals"]["forecast"] == "150.50" and got["totals"]["variance"] == "0.00"
    assert got["unassigned"] is None and got["sources"] == [] and got["mismatches"] == []


async def test_summary_xlsx(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    refs = await _codes(session, actors)
    await login(api, "editor@example.com")
    bid = (await api.post(f"{URL}/budgets", json=_budget(refs, "100", "50.5"))).json()
    await _approve(api, bid["budget"]["id"])
    got = await api.get(f"{URL}/summary.xlsx", params={"project_id": refs["project"], "lang": "tr"})
    assert got.status_code == 200, got.text
    ws = load_workbook(BytesIO(got.content)).active
    assert ws is not None
    values = [[c.value for c in row] for row in ws.iter_rows()]
    names = [r[1] for r in values]
    assert "Örnek kaba inşaat" in names and "  Örnek 1" in names and "Toplam" in names
    total = next(r for r in values if r[1] == "Toplam")
    assert Decimal(str(total[2])) == Decimal("150.5")

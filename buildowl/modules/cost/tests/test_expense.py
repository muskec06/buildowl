from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.models import AuditLog, CostCode, Party
from buildowl.core.users import create_user
from tests.db.fixtures import login

pytestmark = pytest.mark.db
URL = "/api/v1/cost"


async def _refs(session: AsyncSession, actors: dict[str, Any]) -> dict[str, str]:
    org_id = actors["project"].org_id
    code = await session.scalar(select(CostCode.id).where(CostCode.org_id == org_id).limit(1))
    party = Party(org_id=org_id, name="Örnek Belediye")
    session.add(party)
    await session.flush()
    return {"project": str(actors["project"].id), "code": str(code), "party": str(party.id)}


def _expense(refs: dict[str, str], **extra: Any) -> dict[str, Any]:
    return {
        "project_id": refs["project"], "expense_date": "2026-12-11", "cost_code_id": refs["code"],
        "party_id": refs["party"], "description": "Örnek ruhsat harcı", "net": "250.10",
        "vat_rate": "0.20", "reference": "MKB-12",
    } | extra  # fmt: skip


async def test_expense_flow(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    refs = await _refs(session, actors)
    await login(api, "editor@example.com")
    created = await api.post(f"{URL}/expenses", json=_expense(refs))
    assert created.status_code == 201, created.text
    got = created.json()["expense"]
    assert (got["net"], got["vat"], got["gross"]) == ("250.10", "50.02", "300.12")
    eid = got["id"]
    patched = await api.patch(f"{URL}/expenses/{eid}", json={"net": "300", "party_id": None,
                                                            "description": None})  # fmt: skip
    body = patched.json()["expense"]
    assert (body["gross"], body["party_id"], body["description"]) == (
        "360.00", None, "Örnek ruhsat harcı"
    )  # fmt: skip
    doc = (await api.post(f"{URL}/expenses/{eid}/submit")).json()
    assert doc["status"] == "pending" and doc["number"].startswith("GDR-")
    assert (await api.patch(f"{URL}/expenses/{eid}", json={"net": "1"})).status_code == 409
    await login(api, "admin@example.com")
    approved = await api.post(f"/api/v1/documents/{doc['id']}/approve", json={})
    assert approved.json()["status"] == "approved", approved.text

    listed = (await api.get(f"{URL}/expenses", params={"project_id": refs["project"],
                                                      "status": "approved"})).json()  # fmt: skip
    assert [e["id"] for e in listed["items"]] == [eid]
    other = await api.get(f"{URL}/expenses", params={"date_from": "2026-12-12"})
    assert other.json()["items"] == []
    audit = await session.scalars(select(AuditLog.action).where(AuditLog.entity == "cost_expense"))
    assert list(audit)[:2] == ["insert", "update"]


async def test_expense_rules(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    refs = await _refs(session, actors)
    await login(api, "editor@example.com")
    for bad in ({"net": 1.5}, {"net": "0"}, {"net": "1.001"}, {"vat_rate": "1.5"}):
        assert (await api.post(f"{URL}/expenses", json=_expense(refs, **bad))).status_code == 422
    foreign = await api.post(f"{URL}/expenses", json=_expense(refs, cost_code_id=refs["party"]))
    assert foreign.json()["detail"]["code"] == "invalid_reference"

    await create_user(
        session, actors["project"].org_id, email="site@example.com", display_name="site",
        password="uzun-ve-guclu-parola", org_roles=("site",),
    )  # fmt: skip
    await login(api, "site@example.com")
    assert (await api.post(f"{URL}/expenses", json=_expense(refs))).status_code == 403
    assert (await api.get(f"{URL}/expenses")).json()["items"] == []

from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.models import AuditLog, CostCode, Project
from buildowl.core.users import create_user
from tests.db.fixtures import login

pytestmark = pytest.mark.db


async def test_locations_and_work_items(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    project = actors["project"]
    pid = str(project.id)
    code = CostCode(org_id=project.org_id, code="INS-1", name="Örnek kaba inşaat")
    other = Project(org_id=project.org_id, code="P998", name="Örnek diğer proje")
    session.add_all([code, other])
    await session.flush()
    await login(api, "editor@example.com")

    block = await api.post(f"/api/v1/projects/{pid}/locations",
                           json={"code": "B", "name": "B blok", "kind": "block"})  # fmt: skip
    assert block.status_code == 201, block.text
    floor_body = {"code": "B3", "name": "3. kat", "parent_id": block.json()["id"]}
    floor = await api.post(f"/api/v1/projects/{pid}/locations", json=floor_body)
    assert floor.json()["parent_id"] == block.json()["id"]
    dup = await api.post(f"/api/v1/projects/{pid}/locations", json={"code": "B", "name": "x"})
    assert dup.json()["detail"]["code"] == "duplicate_code"
    cycle = await api.patch(f"/api/v1/locations/{block.json()['id']}",
                            json={"parent_id": floor.json()["id"]})  # fmt: skip
    assert cycle.json()["detail"]["code"] == "invalid_parent"

    root = await api.post(f"/api/v1/projects/{pid}/work-items",
                          json={"code": "1", "name": "Örnek kaba yapı"})  # fmt: skip
    leaf_body = {
        "code": "1.1", "name": "Örnek kalıp", "unit": "m2", "quantity": "1200.5",
        "weight": "0.35", "parent_id": root.json()["id"], "cost_code_id": str(code.id),
        "location_id": floor.json()["id"],
    }  # fmt: skip
    leaf = await api.post(f"/api/v1/projects/{pid}/work-items", json=leaf_body,
                          headers={"Idempotency-Key": "w-1"})  # fmt: skip
    assert leaf.status_code == 201, leaf.text
    assert (leaf.json()["quantity"], leaf.json()["weight"]) == ("1200.500", "0.350000")
    for bad in ({"quantity": "-1"}, {"quantity": "1.0001"}, {"weight": "0.1234567"},
                {"code": "1\n2"}, {"code": " "}, {"extra": 1}):  # fmt: skip
        body = {"code": "1.2", "name": "x"} | bad
        response = await api.post(f"/api/v1/projects/{pid}/work-items", json=body)
        assert response.status_code == 422, bad
    others = f"/api/v1/projects/{other.id}/work-items"
    foreign = await api.post(
        others, json={"code": "9", "name": "x", "parent_id": root.json()["id"]}
    )
    assert foreign.json()["detail"]["code"] == "invalid_parent"
    body = {"code": "9", "name": "x", "location_id": floor.json()["id"]}
    wrong_place = await api.post(others, json=body)
    assert wrong_place.json()["detail"]["code"] == "invalid_reference"

    patched = await api.patch(f"/api/v1/work-items/{leaf.json()['id']}",
                              json={"quantity": None, "weight": "0.4", "name": None})  # fmt: skip
    assert patched.json()["quantity"] is None and patched.json()["name"] == "Örnek kalıp"
    listed = (await api.get(f"/api/v1/projects/{pid}/work-items")).json()
    assert [(w["code"], w["weight"]) for w in listed] == [("1", None), ("1.1", "0.400000")]

    # In use: a parent with children, a place referenced by a work item.
    in_use = await api.delete(f"/api/v1/work-items/{root.json()['id']}")
    assert in_use.json()["detail"]["code"] == "in_use"
    assert (await api.delete(f"/api/v1/locations/{floor.json()['id']}")).json()["detail"][
        "code"
    ] == "in_use"
    assert (await api.delete(f"/api/v1/work-items/{leaf.json()['id']}")).status_code == 204
    assert (await api.delete(f"/api/v1/work-items/{root.json()['id']}")).status_code == 204
    assert (await api.get(f"/api/v1/projects/{pid}/work-items")).json() == []
    audit = set(await session.scalars(select(AuditLog.entity).where(AuditLog.entity.in_(
        ("core_location", "core_work_item")))))  # fmt: skip
    assert audit == {"core_location", "core_work_item"}


async def test_structure_needs_permission(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    pid = str(actors["project"].id)
    await create_user(
        session, actors["project"].org_id, email="site@example.com", display_name="S",
        password="uzun-ve-guclu-parola", org_roles=("site",),
    )  # fmt: skip
    await login(api, "site@example.com")
    denied = await api.post(f"/api/v1/projects/{pid}/work-items", json={"code": "1", "name": "x"})
    assert denied.status_code == 403
    assert (await api.get(f"/api/v1/projects/{pid}/work-items")).status_code == 200

from __future__ import annotations

import uuid
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.models import AuditLog, WorkItem
from buildowl.core.users import create_user
from tests.db.fixtures import login

pytestmark = pytest.mark.db
URL = "/api/v1/schedule"


async def _activity(api: AsyncClient, project: str, code: str, duration: int, **extra: Any) -> str:
    body = {"project_id": project, "code": code, "name": f"Örnek iş {code}",
            "duration": duration, **extra}  # fmt: skip
    created = await api.post(f"{URL}/activities", json=body)
    assert created.status_code == 201, created.text
    return created.json()["id"]


async def _link(api: AsyncClient, pred: str, succ: str, **extra: Any) -> Any:
    return await api.post(f"{URL}/dependencies",
                          json={"predecessor_id": pred, "successor_id": succ, **extra})  # fmt: skip


def _by_code(plan: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {a["code"]: a for a in plan["activities"]}


async def test_plan_and_critical_path(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    project = str(actors["project"].id)
    await login(api, "editor@example.com")
    empty = (await api.get(f"{URL}/plan", params={"project_id": project})).json()
    assert (empty["exists"], empty["activities"], empty["can_write"]) == (False, [], True)

    # Mon 2027-01-04 start; Wednesday 6 January is a holiday.
    plan = await api.put(f"{URL}/plan", json={"project_id": project, "start_date": "2027-01-04",
                                              "holidays": ["2027-01-06"]})  # fmt: skip
    assert plan.status_code == 200, plan.text
    a = await _activity(api, project, "A", 3)
    b = await _activity(api, project, "B", 2)
    c = await _activity(api, project, "C", 1)
    m = await _activity(api, project, "M", 0)
    assert (await _link(api, a, b)).status_code == 201
    assert (await _link(api, a, c, kind="SS", lag=1)).status_code == 201
    assert (await _link(api, b, m)).status_code == 201
    assert (await _link(api, c, m)).status_code == 201

    acts = _by_code((await api.get(f"{URL}/plan", params={"project_id": project})).json())
    # A: Mon 4, Tue 5, Thu 7 (6 is a holiday); B: Fri 8, Mon 11; M on Mon 11.
    assert (acts["A"]["planned_start"], acts["A"]["planned_finish"]) == ("2027-01-04", "2027-01-07")
    assert (acts["B"]["planned_start"], acts["B"]["planned_finish"]) == ("2027-01-08", "2027-01-11")
    assert acts["C"]["planned_start"] == "2027-01-05"
    assert acts["M"]["planned_finish"] == "2027-01-11"
    assert [k for k, v in acts.items() if v["critical"]] == ["A", "B", "M"]
    assert acts["C"]["total_float"] == 3

    # A loop and a repeated link are refused.
    assert (await _link(api, m, a)).json()["detail"]["code"] == "schedule_cycle"
    assert (await _link(api, a, a)).json()["detail"]["code"] == "schedule_cycle"
    assert (await _link(api, a, b)).json()["detail"]["code"] == "schedule_duplicate_dependency"

    # Saturday work moves B's finish; a longer C becomes critical.
    await api.put(
        f"{URL}/plan",
        json={
            "project_id": project,
            "start_date": "2027-01-04",
            "holidays": ["2027-01-06"],
            "work_saturday": True,
        },
    )
    patched = await api.patch(f"{URL}/activities/{c}", json={"duration": 6})
    assert patched.status_code == 200, patched.text
    acts = _by_code((await api.get(f"{URL}/plan", params={"project_id": project})).json())
    assert acts["B"]["planned_finish"] == "2027-01-09"
    assert acts["C"]["critical"] is True and acts["B"]["critical"] is False

    # Baseline snapshot; saving again is audited.
    saved = await api.post(f"{URL}/plan/baseline", params={"project_id": project})
    assert saved.json()["baseline_saved_at"] is not None
    assert _by_code(saved.json())["C"]["baseline_finish"] == acts["C"]["planned_finish"]
    await api.patch(f"{URL}/activities/{c}", json={"duration": 1})
    after = _by_code((await api.get(f"{URL}/plan", params={"project_id": project})).json())
    assert after["C"]["baseline_finish"] == acts["C"]["planned_finish"]
    assert after["C"]["planned_finish"] != after["C"]["baseline_finish"]
    await api.post(f"{URL}/plan/baseline", params={"project_id": project})
    audit = await session.scalars(select(AuditLog.action).where(AuditLog.entity == "schedule_plan"))
    assert list(audit).count("update") >= 3

    # Deleting an activity removes its links; deleting a link frees the successor.
    assert (await api.delete(f"{URL}/activities/{b}")).status_code == 204
    final = (await api.get(f"{URL}/plan", params={"project_id": project})).json()
    assert len(final["dependencies"]) == 2
    link = next(d for d in final["dependencies"] if d["successor_id"] == c)
    assert (await api.delete(f"{URL}/dependencies/{link['id']}")).status_code == 204
    final = _by_code((await api.get(f"{URL}/plan", params={"project_id": project})).json())
    assert final["C"]["planned_start"] == "2027-01-04"


async def test_activity_rules(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    project = actors["project"]
    pid = str(project.id)
    item = WorkItem(org_id=project.org_id, project_id=project.id, code="1.1", name="Örnek kalem")
    session.add(item)
    await session.flush()
    await login(api, "editor@example.com")

    # The first activity creates the plan (start = today).
    a = await _activity(api, pid, "A", 2, work_item_id=str(item.id), weight="0.5",
                        not_before="2030-03-04")  # fmt: skip
    plan = (await api.get(f"{URL}/plan", params={"project_id": pid})).json()
    assert plan["exists"] is True and plan["start_date"] is not None
    assert plan["activities"][0]["planned_start"] == "2030-03-04"
    assert plan["finish_date"] == "2030-03-05"

    dup = await api.post(
        f"{URL}/activities", json={"project_id": pid, "code": "A", "name": "x", "duration": 1}
    )
    assert dup.json()["detail"]["code"] == "duplicate_code"
    bad = await api.patch(f"{URL}/activities/{a}", json={"actual_finish": "2030-03-05"})
    assert bad.json()["detail"]["code"] == "schedule_actual_dates"
    ok = await api.patch(
        f"{URL}/activities/{a}", json={"actual_start": "2030-03-04", "actual_finish": "2030-03-06"}
    )
    assert ok.json()["actual_finish"] == "2030-03-06"
    invalid = await api.post(f"{URL}/activities", json={
        "project_id": pid, "code": "B", "name": "x", "duration": 1,
        "work_item_id": str(uuid.uuid4())})  # fmt: skip
    assert invalid.json()["detail"]["code"] == "invalid_reference"

    # The work item in use cannot be deleted.
    gone = await api.delete(f"/api/v1/work-items/{item.id}")
    assert gone.json()["detail"]["code"] == "in_use"

    # Viewers read; they do not write.
    await create_user(session, project.org_id, email="viewer@example.com",
                      display_name="Örnek İzleyici", password="uzun-ve-guclu-parola",
                      org_roles=("viewer",))  # fmt: skip
    await login(api, "viewer@example.com")
    view = await api.get(f"{URL}/plan", params={"project_id": pid})
    assert view.status_code == 200 and view.json()["can_write"] is False
    denied = await api.post(
        f"{URL}/activities", json={"project_id": pid, "code": "Z", "name": "x", "duration": 1}
    )
    assert denied.status_code == 403

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.models import Parameter, WorkItem
from buildowl.core.orgtime import local_today
from tests.db.fixtures import login

pytestmark = pytest.mark.db
URL = "/api/v1/schedule"


async def test_curve_planned_baseline_actual(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    project = actors["project"]
    pid = str(project.id)
    today = await local_today(session, project.org_id)
    item = WorkItem(org_id=project.org_id, project_id=project.id, code="1", name="Örnek kalem",
                    weight=Decimal("1"))  # fmt: skip
    session.add(item)
    await session.flush()
    await login(api, "editor@example.com")

    empty = (await api.get(f"{URL}/curve", params={"project_id": pid})).json()
    assert empty["points"] == [] and empty["behind"] is False

    start = today - timedelta(days=21)
    await api.put(f"{URL}/plan", json={"project_id": pid, "start_date": start.isoformat()})
    for code, duration in (("A", 10), ("B", 20)):
        body = {"project_id": pid, "code": code, "name": f"Örnek {code}", "duration": duration}
        assert (await api.post(f"{URL}/activities", json=body)).status_code == 201
    plan = (await api.get(f"{URL}/plan", params={"project_id": pid})).json()
    a, b = (x["id"] for x in plan["activities"])
    await api.post(f"{URL}/dependencies", json={"predecessor_id": a, "successor_id": b})
    await api.post(f"{URL}/plan/baseline", params={"project_id": pid})

    # Actual: the site module's approved progress (50 % reported three days ago).
    day = (today - timedelta(days=3)).isoformat()
    report = await api.post("/api/v1/site/reports", json={
        "project_id": pid, "report_date": day,
        "progress": [{"work_item_id": str(item.id), "percent": "50"}]})  # fmt: skip
    assert report.status_code == 201, report.text
    doc = (await api.post(f"/api/v1/site/reports/{report.json()['report']['id']}/submit")).json()
    await login(api, "admin@example.com")
    assert (await api.post(f"/api/v1/documents/{doc['id']}/approve", json={})).status_code == 200

    curve = (await api.get(f"{URL}/curve", params={"project_id": pid, "basis": "week"})).json()
    points = curve["points"]
    plan = (await api.get(f"{URL}/plan", params={"project_id": pid})).json()
    assert points[-1]["date"] == plan["finish_date"]
    assert points[-1]["planned"] == "100.00" and points[-1]["baseline"] == "100.00"
    assert all(p["actual"] is None for p in points if p["date"] > today.isoformat())
    past = [p for p in points if p["date"] <= today.isoformat()]
    assert past and all(p["actual"] is not None for p in past)
    assert [p["planned"] for p in points] == sorted((p["planned"] for p in points), key=Decimal)
    assert curve["actual_now"] == "50.00"
    planned_now = Decimal(curve["planned_now"])
    assert Decimal(curve["variance"]) == Decimal("50.00") - planned_now
    assert curve["behind"] is (planned_now - Decimal("50.00") > Decimal("5"))
    assert curve["threshold"] == "5"

    # A project threshold changes the warning.
    session.add(Parameter(org_id=project.org_id, project_id=project.id,
                          key="schedule.delay_threshold", value="100"))  # fmt: skip
    await session.flush()
    relaxed = (await api.get(f"{URL}/curve", params={"project_id": pid})).json()
    assert relaxed["behind"] is False and relaxed["threshold"] == "100"

    daily = (await api.get(f"{URL}/curve", params={"project_id": pid, "basis": "day"})).json()
    assert len(daily["points"]) > len(points)
    bad = await api.get(f"{URL}/curve", params={"project_id": pid, "basis": "year"})
    assert bad.status_code == 422

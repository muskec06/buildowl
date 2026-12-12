from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.events import Event, bus
from buildowl.core.models import WorkItem
from buildowl.modules.site.events import PROGRESS_RECORDED
from tests.db.fixtures import login

pytestmark = pytest.mark.db
URL = "/api/v1/site/reports"


async def _items(session: AsyncSession, project: Any) -> dict[str, str]:
    org_id = project.org_id
    parent = WorkItem(org_id=org_id, project_id=project.id, code="1", name="Örnek kaba yapı")
    session.add(parent)
    await session.flush()
    leaves = [
        WorkItem(org_id=org_id, project_id=project.id, parent_id=parent.id, code="1.1",
                 name="Örnek kalıp", unit="m2", quantity=Decimal("200"), weight=Decimal("0.6")),
        WorkItem(org_id=org_id, project_id=project.id, parent_id=parent.id, code="1.2",
                 name="Örnek demir", weight=Decimal("0.4")),
    ]  # fmt: skip
    session.add_all(leaves)
    await session.flush()
    return {w.code: str(w.id) for w in (parent, *leaves)}


async def _approve(api: AsyncClient, rid: str) -> None:
    doc = (await api.post(f"{URL}/{rid}/submit")).json()
    assert doc["status"] == "pending", doc
    await login(api, "admin@example.com")
    approved = await api.post(f"/api/v1/documents/{doc['id']}/approve", json={})
    assert approved.json()["status"] == "approved", approved.text
    await login(api, "editor@example.com")


async def test_progress_entries_count_once_approved(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    project = str(actors["project"].id)
    ids = await _items(session, actors["project"])
    seen: list[Event] = []

    async def handler(event: Event, _: AsyncSession) -> None:
        seen.append(event)

    bus.subscribe(PROGRESS_RECORDED, handler)
    try:
        await login(api, "editor@example.com")
        day1 = {"project_id": project, "report_date": "2026-12-10", "progress": [
            {"work_item_id": ids["1.1"], "quantity": "60"},
            {"work_item_id": ids["1.2"], "percent": "50"},
        ]}  # fmt: skip
        created = await api.post(URL, json=day1)
        assert created.status_code == 201, created.text
        body = created.json()
        assert [(p["code"], p["completion"], p["previous_percent"]) for p in body["progress"]] == [
            ("1.1", "30.00", None), ("1.2", "50.00", None)
        ]  # fmt: skip

        summary = (await api.get("/api/v1/site/progress", params={"project_id": project})).json()
        assert summary["physical_percent"] == "0.00" and summary["reported_at"] is None
        assert [i["code"] for i in summary["items"]] == ["1.1", "1.2"]  # leaves only

        await _approve(api, body["report"]["id"])
        summary = (await api.get("/api/v1/site/progress", params={"project_id": project})).json()
        assert summary["physical_percent"] == "38.00"  # 0.6 × 30 + 0.4 × 50
        assert summary["reported_at"] == "2026-12-10"
        assert summary["items"][0]["quantity"] == "60.000"
        assert [e.payload["physical_percent"] for e in seen] == ["38.00"]

        # Next day: going backwards needs a reason; the previous state is shown.
        day2 = {"project_id": project, "report_date": "2026-12-11",
                "progress": [{"work_item_id": ids["1.2"], "percent": "40"}]}  # fmt: skip
        back = await api.post(URL, json=day2)
        assert back.json()["detail"]["code"] == "progress_backwards"
        day2["progress"][0]["reason"] = "Örnek: hatalı ölçüm düzeltildi"  # type: ignore[index]
        ok = await api.post(URL, json=day2)
        assert ok.status_code == 201, ok.text
        line = ok.json()["progress"][0]
        assert (line["previous_percent"], line["backwards"]) == ("50.00", True)

        # Clearing the lines of the draft; a report without entries publishes nothing.
        rid = ok.json()["report"]["id"]
        cleared = await api.patch(f"{URL}/{rid}", json={"progress": []})
        assert cleared.json()["progress"] == []
        await _approve(api, rid)
        assert len(seen) == 1

        old = await api.get(
            "/api/v1/site/progress", params={"project_id": project, "as_of": "2026-12-09"}
        )
        assert old.json()["physical_percent"] == "0.00"
    finally:
        bus._handlers[PROGRESS_RECORDED].remove((None, handler))  # pyright: ignore[reportPrivateUsage]


async def test_progress_rules(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    project = str(actors["project"].id)
    ids = await _items(session, actors["project"])
    await login(api, "editor@example.com")

    def report(*lines: dict[str, Any]) -> dict[str, Any]:
        return {"project_id": project, "report_date": "2026-12-10", "progress": list(lines)}

    for bad in (
        [{"work_item_id": ids["1.1"]}],
        [{"work_item_id": ids["1.1"], "quantity": "1", "percent": "1"}],
        [{"work_item_id": ids["1.2"], "percent": "100.5"}],
        [{"work_item_id": ids["1.2"], "percent": "10.125"}],
        [{"work_item_id": ids["1.1"], "quantity": "-1"}],
        [
            {"work_item_id": ids["1.2"], "percent": "1"},
            {"work_item_id": ids["1.2"], "percent": "2"},
        ],
    ):
        assert (await api.post(URL, json=report(*bad))).status_code == 422, bad
    for line, code in (
        ({"work_item_id": ids["1"], "percent": "10"}, "progress_parent_item"),
        ({"work_item_id": ids["1.2"], "quantity": "10"}, "progress_no_plan"),
        ({"work_item_id": project, "percent": "10"}, "invalid_reference"),
    ):
        response = await api.post(URL, json=report(line))
        assert response.json()["detail"]["code"] == code, response.text
    capped = await api.post(URL, json=report({"work_item_id": ids["1.1"], "quantity": "250"}))
    assert capped.json()["progress"][0]["completion"] == "100.00"

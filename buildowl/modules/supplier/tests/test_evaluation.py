from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.models import Parameter
from buildowl.modules.supplier.tests.test_api import URL, _party
from tests.db.fixtures import login

pytestmark = pytest.mark.db
SCORES = {"quality": 5, "time": 2, "price": 4, "communication": 4}


async def test_evaluations(api: AsyncClient, session: AsyncSession, actors: dict[str, Any]) -> None:
    pid = await _party(session, actors, "Örnek Tedarikçi", "supplier")
    project = str(actors["project"].id)
    url = f"{URL}/suppliers/{pid}/evaluations"
    body = {"project_id": project, "evaluated_on": "2026-12-11", "scores": SCORES, "note": "İyi"}

    await login(api, "editor@example.com")
    empty = (await api.get(url)).json()
    assert empty["criteria"] == ["quality", "time", "price", "communication"]
    assert (empty["count"], empty["average"]) == (0, None)
    assert empty["delivery"] in (
        None,
        {"orders": 0, "late": 0, "on_time": 0, "average_delay": None},
    )

    missing = await api.post(url, json=body | {"scores": {"quality": 5}})
    assert missing.json()["detail"]["code"] == "invalid_scores"
    out_of_range = await api.post(url, json=body | {"scores": SCORES | {"time": 6}})
    assert out_of_range.json()["detail"]["code"] == "invalid_scores"
    assert (await api.post(url, json=body | {"scores": SCORES | {"time": 2.5}})).status_code == 422
    first = await api.post(url, json=body)
    assert first.status_code == 201, first.text
    second = await api.post(url, json=body | {"scores": {k: 4 for k in SCORES}})
    summary = second.json()
    assert summary["count"] == 2
    # (15/4 + 16/4) / 2 = 3.875 -> 3.88
    assert summary["average"] == "3.88"
    assert summary["by_criterion"] == {
        "quality": "4.50", "time": "3.00", "price": "4.00", "communication": "4.00",
    }  # fmt: skip
    newest = summary["items"][0]
    assert (newest["average"], newest["evaluator_name"]) == ("4.00", "editor")

    await login(api, "admin@example.com")  # an admin may remove anyone's evaluation
    assert (await api.delete(f"{URL}/evaluations/{newest['id']}")).status_code == 204
    await login(api, "pm@example.com")  # project role only: no supplier permission
    assert (await api.post(url, json=body)).status_code == 403


async def test_criteria_from_org_setting(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    value = "quality, safety, Bad Code, quality"  # invalid and repeated codes are dropped
    org_id = actors["project"].org_id
    session.add(Parameter(org_id=org_id, project_id=None, key="supplier.criteria", value=value))
    await session.flush()
    pid = await _party(session, actors, "Örnek Tedarikçi", "supplier")
    await login(api, "admin@example.com")
    url = f"{URL}/suppliers/{pid}/evaluations"
    assert (await api.get(url)).json()["criteria"] == ["quality", "safety"]
    body = {"project_id": str(actors["project"].id), "evaluated_on": "2026-12-11",
            "scores": {"quality": 3, "safety": 5}}  # fmt: skip
    assert (await api.post(url, json=body)).json()["average"] == "4.00"

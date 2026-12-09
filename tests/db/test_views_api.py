from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.models import AuditLog
from tests.db.fixtures import login

pytestmark = pytest.mark.db

STATE = {"sort": [{"id": "number", "desc": True}], "columns": ["number", "party"], "filter": "ab"}


async def test_saved_views_are_per_user_and_audited(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    await login(api, "editor@example.com")
    body = {"list_key": "contract.contracts", "name": "Benim", "state": STATE}
    saved = (await api.put("/api/v1/views", json=body)).json()
    assert saved["state"] == STATE

    replaced = await api.put("/api/v1/views", json={**body, "state": {"filter": "x"}})
    assert replaced.json()["id"] == saved["id"]
    listed = (await api.get("/api/v1/views", params={"list_key": "contract.contracts"})).json()
    assert [(v["name"], v["state"]) for v in listed] == [("Benim", {"filter": "x"})]
    assert (await api.get("/api/v1/views", params={"list_key": "other"})).json() == []

    audited = await session.scalar(
        select(AuditLog).where(AuditLog.entity == "core_saved_view").limit(1)
    )
    assert audited is not None

    await login(api, "pm@example.com")
    assert (await api.get("/api/v1/views", params={"list_key": "contract.contracts"})).json() == []
    assert (await api.delete(f"/api/v1/views/{saved['id']}")).status_code == 404

    await login(api, "editor@example.com")
    assert (await api.delete(f"/api/v1/views/{saved['id']}")).status_code == 204
    assert (await api.get("/api/v1/views", params={"list_key": "contract.contracts"})).json() == []


async def test_saved_view_validation(api: AsyncClient, actors: dict[str, Any]) -> None:
    await login(api, "editor@example.com")
    big = {"list_key": "a", "name": "x", "state": {"blob": "x" * 20_000}}
    response = await api.put("/api/v1/views", json=big)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "view_too_large"
    bad_key = await api.put("/api/v1/views", json={"list_key": "A B", "name": "x", "state": {}})
    assert bad_key.status_code == 422

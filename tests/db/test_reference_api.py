from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.models import CostCode, Party
from tests.db.fixtures import login

pytestmark = pytest.mark.db


async def test_parties_and_cost_codes(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    org_id = actors["project"].org_id
    session.add(Party(org_id=org_id, name="Örnek Tedarikçi", roles=["supplier"]))
    root = CostCode(org_id=org_id, code="T-INS", name="İnşaat")
    session.add(root)
    await session.flush()
    session.add(CostCode(org_id=org_id, parent_id=root.id, code="T-INS.1", name="Kaba"))
    await session.flush()

    await login(api, "pm@example.com")  # project role only: names are still readable
    parties = (await api.get("/api/v1/parties")).json()
    assert "Örnek Tedarikçi" in [p["name"] for p in parties]
    suppliers = (await api.get("/api/v1/parties", params={"role": "supplier"})).json()
    assert [p["name"] for p in suppliers] == ["Örnek Tedarikçi"]

    codes = (await api.get("/api/v1/cost-codes")).json()
    assert {"T-INS", "T-INS.1"} <= {c["code"] for c in codes}
    roots = (await api.get("/api/v1/cost-codes", params={"roots_only": True})).json()
    assert "T-INS.1" not in {c["code"] for c in roots}


async def test_reference_needs_login(api: AsyncClient) -> None:
    assert (await api.get("/api/v1/parties")).status_code == 401

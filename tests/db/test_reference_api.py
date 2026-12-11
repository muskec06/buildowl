from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.models import AuditLog, CostCode, Party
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


async def test_party_card_write(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    await login(api, "admin@example.com")
    body = {"name": "Örnek Yapı Ltd", "roles": ["supplier", "subcontractor", "supplier"],
            "tax_no": "1234567890", "email": "info@ornek.example"}  # fmt: skip
    created = await api.post("/api/v1/parties", json=body)
    assert created.status_code == 201, created.text
    party = created.json()
    assert party["roles"] == ["subcontractor", "supplier"] and party["phone"] is None
    pid = party["id"]

    dup = await api.post("/api/v1/parties", json={"name": "  örnek yapı ltd "})
    assert (dup.status_code, dup.json()["detail"]["code"]) == (409, "duplicate_party_name")
    bad = await api.post("/api/v1/parties", json={"name": "X", "email": "not-an-email"})
    assert bad.status_code == 422

    change = {"phone": "0212 000 00 00", "name": None, "email": None}
    patched = await api.patch(f"/api/v1/parties/{pid}", json=change)
    assert patched.status_code == 200, patched.text
    assert (patched.json()["name"], patched.json()["email"]) == ("Örnek Yapı Ltd", None)
    taken = await api.patch(f"/api/v1/parties/{pid}", json={"name": "taşeron"})  # actors' party
    assert taken.json()["detail"]["code"] == "duplicate_party_name"
    assert (await api.get(f"/api/v1/parties/{pid}")).json()["phone"] == "0212 000 00 00"

    actions = await session.scalars(
        select(AuditLog.action).where(AuditLog.entity == "core_party", AuditLog.entity_id == pid)
    )
    assert sorted(actions) == ["insert", "update"]

    await login(api, "pm@example.com")  # project role only: names, not the card
    assert (await api.get(f"/api/v1/parties/{pid}")).status_code == 403
    assert (await api.post("/api/v1/parties", json={"name": "Y"})).status_code == 403

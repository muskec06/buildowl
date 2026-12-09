from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.modules import set_module_enabled
from tests.db.fixtures import login

pytestmark = pytest.mark.db
URL = "/api/v1/finance/payments"


def _body(actors: dict[str, Any], **kw: Any) -> dict[str, Any]:
    k = actors["contract"]
    return {
        "project_id": str(k.project_id), "party_id": str(k.party_id),
        "payment_date": "2026-12-05", "amount": "1500.00", "method": "cheque",
        "reference": "D-1",
        "allocations": [{"kind": "advance", "target_id": str(k.id), "amount": "1000.00"}],
    } | kw  # fmt: skip


async def test_payment_flow(api: AsyncClient, actors: dict[str, Any]) -> None:
    await login(api, "admin@example.com")
    created = await api.post(URL, json=_body(actors))
    assert created.status_code == 201, created.text
    body = created.json()
    payment = body["payment"]
    assert (payment["allocated"], payment["unallocated"], payment["status"]) == (
        "1000.00", "500.00", "draft"
    )  # fmt: skip
    [alloc] = body["allocations"]
    # the contract has no advance: allocating to it exceeds the debt (warning, not refusal)
    assert (alloc["due"], alloc["open"], alloc["exceeds_debt"]) == ("0.00", "-1000.00", True)

    floats = await api.post(URL, json=_body(actors, amount=1.5))
    assert floats.status_code == 422
    over = await api.post(URL, json=_body(actors, amount="999.99"))
    assert over.json()["detail"]["code"] == "allocation_exceeds_payment"

    pid = payment["id"]
    patched = await api.patch(f"{URL}/{pid}", json={"allocations": []})
    assert patched.json()["payment"]["unallocated"] == "1500.00"
    listed = (await api.get(URL, params={"project_id": payment["project_id"]})).json()
    assert [i["id"] for i in listed["items"]] == [pid]
    doc = (await api.post(f"{URL}/{pid}/submit")).json()
    assert doc["status"] == "pending" and doc["number"].startswith("ODM-")
    locked = await api.patch(f"{URL}/{pid}", json={"amount": "1.00"})
    assert locked.json()["detail"]["code"] == "document_locked"

    await login(api, "pm@example.com")  # contract approver only: no finance permission
    assert (await api.get(f"{URL}/{pid}")).status_code == 403


async def test_endpoints_off_with_module(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    await set_module_enabled(session, actors["project"].org_id, "finance", False)
    await login(api, "admin@example.com")
    assert (await api.get(URL)).status_code == 404

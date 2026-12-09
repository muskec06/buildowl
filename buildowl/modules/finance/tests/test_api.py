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


async def test_cheque_endpoints(api: AsyncClient, actors: dict[str, Any]) -> None:
    await login(api, "admin@example.com")
    party = str(actors["contract"].party_id)
    body = {"direction": "received", "bank": "Örnek Bank", "cheque_no": "7", "drawer": "K",
            "party_id": party, "due_date": "2020-01-31", "amount": "250.00"}  # fmt: skip
    created = await api.post("/api/v1/finance/cheques", json=body)
    assert created.status_code == 201, created.text
    cheque = created.json()["cheque"]
    assert (cheque["status"], cheque["overdue"]) == ("portfolio", True)
    assert cheque["next_statuses"] == ["bounced", "endorsed", "paid", "returned"]
    url = f"/api/v1/finance/cheques/{cheque['id']}"
    moved = await api.post(url + "/status", json={"status": "paid", "on": "2020-02-01"})
    assert moved.json()["cheque"]["overdue"] is False
    assert [h["to_status"] for h in moved.json()["history"]] == ["portfolio", "paid"]
    again = await api.post(url + "/status", json={"status": "bounced"})
    assert (again.status_code, again.json()["detail"]["code"]) == (409, "invalid_transition")
    listed = (await api.get("/api/v1/finance/cheques", params={"status": "paid"})).json()
    assert [i["id"] for i in listed["items"]] == [cheque["id"]]
    assert (await api.get("/api/v1/finance/cheques", params={"overdue": True})).json()[
        "items"
    ] == []


async def test_cash_flow_endpoints(api: AsyncClient, actors: dict[str, Any]) -> None:
    await login(api, "admin@example.com")
    params = {"project_id": str(actors["project"].id)}
    flow = (await api.get("/api/v1/finance/cash-flow", params=params)).json()
    assert (flow["months"], flow["total"], flow["open_debt"]) == ([], "0.00", "0.00")
    book = await api.get("/api/v1/finance/cash-flow.xlsx", params=params | {"lang": "en"})
    assert book.status_code == 200 and book.content[:2] == b"PK"
    await login(api, "pm@example.com")  # no finance permission
    assert (await api.get("/api/v1/finance/cash-flow", params=params)).status_code == 403

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.models import Role, RolePermission
from buildowl.core.modules import set_module_enabled
from buildowl.core.users import create_user
from buildowl.modules.contract import service
from buildowl.modules.contract.schemas import ClaimCreate
from tests.db.fixtures import login

pytestmark = pytest.mark.db
BASE = "/api/v1/contract/contracts"


def _new(actors: dict[str, Any], number: str, amount: str = "250000.00") -> dict[str, Any]:
    return {
        "project_id": str(actors["project"].id),
        "number": number,
        "party_id": str(actors["contract"].party_id),
        "amount": amount,
        "end_date": "2027-06-30",
    }


async def test_create_list_update(api: AsyncClient, actors: dict[str, Any]) -> None:
    assert (await api.get(BASE)).status_code == 401
    await login(api, "editor@example.com")
    created = await api.post(BASE, json=_new(actors, "2"))
    assert created.status_code == 201, created.text
    body = created.json()
    assert (body["status"], body["amount"], body["number_series"]) == ("draft", "250000.00", None)
    dup = await api.post(BASE, json=_new(actors, "2"))
    assert (dup.status_code, dup.json()["detail"]["code"]) == (409, "duplicate_number")
    floats = await api.post(BASE, json={**_new(actors, "3"), "amount": 1.5})
    assert floats.status_code == 422

    first = (await api.get(BASE, params={"limit": 1})).json()
    assert [i["number"] for i in first["items"]] == ["2"] and first["next_cursor"]
    rest = (await api.get(BASE, params={"limit": 1, "cursor": first["next_cursor"]})).json()
    assert [i["number"] for i in rest["items"]] == ["1"] and rest["next_cursor"] is None
    since = (await api.get(BASE, params={"updated_after": body["changed_at"]})).json()
    assert since["items"] == []
    naive = await api.get(BASE, params={"updated_after": "2026-01-01T00:00:00"})
    assert naive.json()["detail"]["code"] == "timezone_required"

    patched = await api.patch(f"{BASE}/{body['id']}", json={"extra_work": "50000.00"})
    assert patched.json()["extra_work"] == "50000.00"
    assert (await api.patch(f"{BASE}/{body['id']}", json={"amount": None})).status_code == 422
    since = (await api.get(BASE, params={"updated_after": body["changed_at"]})).json()
    assert [i["number"] for i in since["items"]] == ["2"]
    detail = (await api.get(f"{BASE}/{body['id']}")).json()
    assert detail["summary"]["current_amount"] == "300000.00"
    assert detail["document"]["status"] == "draft"
    drafts = (await api.get(BASE, params={"status": "approved"})).json()
    assert drafts["items"] == []


async def test_idempotency(api: AsyncClient, actors: dict[str, Any]) -> None:
    await login(api, "editor@example.com")
    headers = {"Idempotency-Key": "k-1"}
    one = await api.post(BASE, json=_new(actors, "7"), headers=headers)
    two = await api.post(BASE, json=_new(actors, "7"), headers=headers)
    assert one.status_code == two.status_code == 201
    assert one.json() == two.json() and two.headers["idempotent-replay"] == "true"
    other = await api.post(BASE, json=_new(actors, "8"), headers=headers)
    assert other.json()["detail"]["code"] == "idempotency_key_reused"


async def test_submit_approve_comment_history(api: AsyncClient, actors: dict[str, Any]) -> None:
    await login(api, "editor@example.com")
    contract_id = (await api.post(BASE, json=_new(actors, "5"))).json()["id"]
    doc = (await api.post(f"{BASE}/{contract_id}/submit")).json()
    assert doc["status"] == "pending" and doc["number"].startswith("SOZ-")
    assert doc["amount"] == "250000.00" and len(doc["steps"]) == 1
    locked = await api.patch(f"{BASE}/{contract_id}", json={"amount": "1.00"})
    assert (locked.status_code, locked.json()["detail"]["code"]) == (409, "document_locked")
    own = await api.post(f"/api/v1/documents/{doc['id']}/approve", json={})
    assert own.json()["detail"]["code"] == "segregation_of_duties"
    note = await api.post(f"/api/v1/documents/{doc['id']}/comments", json={"body": "Ekler tamam"})
    assert note.status_code == 201

    await login(api, "pm@example.com")
    inbox = (await api.get("/api/v1/approvals/pending")).json()
    assert [d["id"] for d in inbox] == [doc["id"]]
    assert inbox[0]["actions"] == ["approve", "return", "comment"]
    assert inbox[0]["summary"]["subject"] == "5" and inbox[0]["summary"]["party"]
    assert inbox[0]["amount"] is None and inbox[0]["amount_hidden"] is True  # may not see it
    approved = await api.post(f"/api/v1/documents/{doc['id']}/approve", json={"note": "uygun"})
    assert approved.json()["status"] == "approved"
    again = await api.post(f"/api/v1/documents/{doc['id']}/approve", json={})
    assert again.json()["detail"]["code"] == "invalid_transition"
    comments = (await api.get(f"/api/v1/documents/{doc['id']}/comments")).json()
    assert [c["body"] for c in comments] == ["Ekler tamam"]
    history = (await api.get(f"/api/v1/documents/{doc['id']}/history")).json()
    assert {h["entity"] for h in history} >= {"core_document", "contract_contract"}
    told = [(h["event"], h["note"]) for h in history if h["event"]]
    assert told == [("created", None), ("submitted", None), ("approved", None)]
    assert approved.json()["steps"][0]["note"] == "uygun"
    assert all(h["user_name"] for h in history)
    assert comments[0]["author_name"] == history[0]["user_name"]

    paper = (await api.get(f"/api/v1/documents/{doc['id']}/printout")).json()
    assert paper["org_name"] and paper["project_name"] == actors["project"].name
    assert paper["prepared_by"] == comments[0]["author_name"]
    assert [(s["status"], s["decided_by"]) for s in paper["steps"]] == [
        ("approved", paper["approved_by"])
    ]
    assert paper["approved_by"] and paper["approved_by"] != paper["prepared_by"]


async def test_correction(api: AsyncClient, session: AsyncSession, actors: dict[str, Any]) -> None:
    await login(api, "editor@example.com")
    created = (await api.post(BASE, json=_new(actors, "9"))).json()
    fixed = await api.post(
        f"{BASE}/{created['id']}/correct",
        json={"reason": "bedel hatalı", "changes": {"amount": "260000.00"}},
    )
    assert fixed.status_code == 201, fixed.text
    assert (fixed.json()["number"], fixed.json()["amount"]) == ("9/R1", "260000.00")
    old = (await api.get(f"{BASE}/{created['id']}")).json()
    assert old["document"]["status"] == "cancelled"

    data = ClaimCreate(period_end=date(2026, 11, 30), gross=Decimal("10.00"))
    await service.record_claim(session, actors["editor"], actors["contract"].id, data)
    blocked = await api.post(f"{BASE}/{actors['contract'].id}/correct", json={"reason": "x"})
    assert blocked.json()["detail"]["code"] == "contract_has_claims"


async def test_masking_scope_and_module_switch(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    org_id, project = actors["project"].org_id, actors["project"]
    reader = Role(org_id=org_id, code="reader", name="Okur")
    session.add(reader)
    await session.flush()
    session.add(RolePermission(role_id=reader.id, permission="contract.read"))
    await create_user(
        session, org_id, email="r@example.com", display_name="R",
        password="uzun-ve-guclu-parola", project_roles=((project.id, "reader"),),
    )  # fmt: skip
    await login(api, "r@example.com")
    items = (await api.get(BASE)).json()["items"]
    assert [(i["number"], i["amount"]) for i in items] == [("1", None)]
    detail = (await api.get(f"{BASE}/{actors['contract'].id}")).json()
    assert detail["summary"]["current_amount"] is None and detail["document"]["amount"] is None
    assert (await api.post(BASE, json=_new(actors, "4"))).status_code == 403

    await set_module_enabled(session, org_id, "contract", False)
    off = await api.get(BASE)
    assert (off.status_code, off.json()["detail"]["code"]) == (404, "module_disabled")

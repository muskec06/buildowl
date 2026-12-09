from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient

from tests.db.fixtures import login

pytestmark = pytest.mark.db


def _claims(actors: dict[str, Any]) -> str:
    return f"/api/v1/contract/contracts/{actors['contract'].id}/claims"


async def test_preview_create_update(api: AsyncClient, actors: dict[str, Any]) -> None:
    await login(api, "editor@example.com")
    data = {"period_end": "2026-10-31", "gross": "100.00"}
    preview = await api.post(_claims(actors) + "/preview", json=data)
    result = preview.json()["result"]
    # default rates: retention 5, overhead 0.50, stamp 0.95 (‰9.48) -> net 93.55, VAT 20
    assert (result["total_deductions"], result["net"], result["payable"]) == (
        "6.45", "93.55", "113.55"
    )  # fmt: skip
    assert preview.json()["warnings"] == []

    created = await api.post(_claims(actors), json=data)
    assert created.status_code == 201, created.text
    claim = created.json()["claim"]
    assert claim["payable"] == "113.55" and claim["status"] == "draft"
    claim_id = claim["id"]

    patched = await api.patch(f"/api/v1/contract/claims/{claim_id}",
                              json={"gross": "200.00", "stamp_manual": "1.00"})  # fmt: skip
    body = patched.json()["claim"]
    assert (body["gross"], body["stamp"], body["retention"]) == ("200.00", "1.00", "10.00")
    cleared = await api.patch(f"/api/v1/contract/claims/{claim_id}", json={"stamp_manual": None})
    assert cleared.json()["claim"]["stamp"] == "1.90"
    assert (await api.patch(f"/api/v1/contract/claims/{claim_id}",
                            json={"gross": None})).status_code == 422  # fmt: skip

    second = await api.post(_claims(actors), json={"period_end": "2026-09-30", "gross": "5.00"})
    assert second.json()["warnings"] == ["claim_period_before_last"]
    dup = await api.post(_claims(actors) + "/preview", json=data)
    assert dup.json()["warnings"] == ["claim_period_duplicate"]
    big = await api.post(_claims(actors) + "/preview",
                         json={"period_end": "2026-12-31", "gross": "6000000.00"})  # fmt: skip
    assert "claims_exceed_contract" in big.json()["warnings"]

    params = {"contract_id": str(actors["contract"].id), "limit": 1}
    listed = (await api.get("/api/v1/contract/claims", params=params)).json()
    assert len(listed["items"]) == 1 and listed["next_cursor"]
    assert listed["items"][0]["contract_number"] == actors["contract"].number
    assert listed["items"][0]["party_id"] == str(actors["contract"].party_id)
    period = (await api.get("/api/v1/contract/claims",
                            params={"period_to": "2026-09-30"})).json()  # fmt: skip
    assert [i["gross"] for i in period["items"]] == ["5.00"]


async def test_submit_approve_correct(api: AsyncClient, actors: dict[str, Any]) -> None:
    await login(api, "editor@example.com")
    created = await api.post(
        _claims(actors), json={"period_end": "2026-11-30", "gross": "150000.00"}
    )
    claim_id = created.json()["claim"]["id"]
    doc = (await api.post(f"/api/v1/contract/claims/{claim_id}/submit")).json()
    assert doc["status"] == "pending" and [s["sequence"] for s in doc["steps"]] == [1, 2]
    locked = await api.patch(f"/api/v1/contract/claims/{claim_id}", json={"gross": "1.00"})
    assert locked.json()["detail"]["code"] == "document_locked"

    await login(api, "pm@example.com")
    assert (await api.post(f"/api/v1/documents/{doc['id']}/approve", json={})).status_code == 200
    await login(api, "gm@example.com")
    final = await api.post(f"/api/v1/documents/{doc['id']}/approve", json={})
    assert final.json()["status"] == "approved"

    await login(api, "editor@example.com")  # holds pm: may cancel an approved claim
    correction = {"reason": "metraj", "changes": {"gross": "140000.00"}}
    fixed = await api.post(f"/api/v1/contract/claims/{claim_id}/correct", json=correction)
    assert fixed.status_code == 201, fixed.text
    assert fixed.json()["claim"]["gross"] == "140000.00"
    assert fixed.json()["document"]["status"] == "draft"
    old = (await api.get(f"/api/v1/contract/claims/{claim_id}")).json()
    assert old["document"]["status"] == "cancelled"
    assert old["warnings"] == []  # cancelled claim is left out of totals


async def test_contract_with_claims_cannot_be_cancelled(
    api: AsyncClient, actors: dict[str, Any]
) -> None:
    contract_url = f"/api/v1/contract/contracts/{actors['contract'].id}"
    await login(api, "editor@example.com")
    await api.post(_claims(actors), json={"period_end": "2026-11-30", "gross": "10.00"})
    detail = (await api.get(contract_url)).json()
    response = await api.post(f"/api/v1/documents/{detail['document']['id']}/cancel",
                              json={"reason": "yanlış"})  # fmt: skip
    assert (response.status_code, response.json()["detail"]["code"]) == (
        409, "contract_has_claims"
    )  # fmt: skip
    detail = (await api.get(contract_url)).json()
    assert detail["document"]["status"] == "draft"

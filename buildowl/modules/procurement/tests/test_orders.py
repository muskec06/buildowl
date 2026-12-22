from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.models import AuditLog
from buildowl.core.users import create_user
from buildowl.modules.procurement.tests.test_api import URL, _approved_request, _refs
from tests.db.fixtures import login

pytestmark = pytest.mark.db


async def _users(session: AsyncSession, actors: dict[str, Any]) -> None:
    for name, role in (("buyer", "purchasing"), ("approver", "approver"), ("site", "site")):
        await create_user(
            session, actors["project"].org_id, email=f"{name}@example.com", display_name=name,
            password="uzun-ve-guclu-parola", org_roles=(role,),
        )  # fmt: skip


async def _approve(api: AsyncClient, doc_id: str) -> None:
    await login(api, "approver@example.com")
    ok = await api.post(f"/api/v1/documents/{doc_id}/approve", json={})
    assert ok.json()["status"] == "approved", ok.text


async def _ordered_quote(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> tuple[dict[str, str], dict[str, Any]]:
    """An approved request (cement 10 ton, sand 2.5 m3) with one complete quote; buyer in."""
    refs = await _refs(session, actors)
    await _users(session, actors)
    detail = await _approved_request(api, refs)
    cement, sand = (ln["id"] for ln in detail["lines"])
    await login(api, "buyer@example.com")
    lines = [
        {"request_line_id": cement, "unit_price": "2500"},
        {"request_line_id": sand, "unit_price": "400", "vat_rate": "0.10"},
    ]
    body = {"request_id": detail["request"]["id"], "party_id": refs["a"],
            "quote_date": "2026-12-12", "lines": lines}  # fmt: skip
    quote = await api.post(f"{URL}/quotes", json=body)
    assert quote.status_code == 201, quote.text
    return refs, quote.json()["quote"]


async def test_order_from_quote_and_deliveries(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    refs, quote = await _ordered_quote(api, session, actors)
    mixed = {"quote_id": quote["id"], "project_id": refs["project"], "order_date": "2026-12-13"}
    assert (await api.post(f"{URL}/orders", json=mixed)).status_code == 422
    created = await api.post(f"{URL}/orders", json={"quote_id": quote["id"],
                                                    "order_date": "2026-12-13"})  # fmt: skip
    assert created.status_code == 201, created.text
    order, lines = created.json()["order"], created.json()["lines"]
    # 10 × 2500 = 25000 (+20 % = 5000); 2.5 × 400 = 1000 (+10 % = 100)
    assert (order["net"], order["vat"], order["gross"]) == ("26000.00", "5100.00", "31100.00")
    assert (order["party_id"], order["request_id"]) == (refs["a"], quote["request_id"])
    cement, sand = (ln["id"] for ln in lines)

    # more than requested is a warning on the draft, not a refusal
    more = await api.patch(f"{URL}/orders/{order['id']}",
                           json={"quantities": [{"id": cement, "quantity": "12"}]})  # fmt: skip
    assert [ln["exceeds_request"] for ln in more.json()["lines"]] == [True, False]
    back = await api.patch(f"{URL}/orders/{order['id']}",
                           json={"quantities": [{"id": cement, "quantity": "10"}]})  # fmt: skip
    assert back.json()["lines"][0]["exceeds_request"] is False
    locked_quote = await api.patch(f"{URL}/quotes/{quote['id']}", json={"note": "x"})
    assert locked_quote.json()["detail"]["code"] == "quote_ordered"
    compared = await api.get(f"{URL}/requests/{quote['request_id']}/comparison")
    assert [q["ordered"] for q in compared.json()["quotes"]] == [True]
    replace = await api.patch(f"{URL}/orders/{order['id']}", json={"lines": []})
    assert replace.status_code == 422

    delivery = {"order_id": order["id"], "delivered_on": "2026-12-14", "waybill_no": "IRS-1",
                "lines": [{"order_line_id": cement, "quantity": "4"}]}  # fmt: skip
    early = await api.post(f"{URL}/deliveries", json=delivery)
    assert early.json()["detail"]["code"] == "order_not_approved"
    doc = (await api.post(f"{URL}/orders/{order['id']}/submit")).json()
    assert doc["number"].startswith("SPR-") and doc["amount"] == "31100.00"
    await _approve(api, doc["id"])

    await login(api, "site@example.com")  # site staff receive goods
    first = await api.post(f"{URL}/deliveries", json=delivery)
    assert first.status_code == 201, first.text
    second = delivery | {
        "waybill_no": "IRS-2",
        "lines": [
            {"order_line_id": cement, "quantity": "6"},
            {"order_line_id": sand, "quantity": "1.5"},
        ],
    }
    assert (await api.post(f"{URL}/deliveries", json=second)).status_code == 201
    over = delivery | {"lines": [{"order_line_id": sand, "quantity": "1.001"}]}
    refused = await api.post(f"{URL}/deliveries", json=over)
    assert refused.json()["detail"]["code"] == "delivery_exceeds_order"

    got = (await api.get(f"{URL}/orders/{order['id']}")).json()
    assert [(ln["delivered"], ln["open"]) for ln in got["lines"]] == [
        ("10.000", "0.000"), ("1.500", "1.000")
    ]  # fmt: skip
    assert got["order"]["fully_delivered"] is False
    assert got["order"]["gross"] is None  # site staff do not see amounts
    listed = (await api.get(f"{URL}/orders/{order['id']}/deliveries")).json()
    assert [d["waybill_no"] for d in listed] == ["IRS-1", "IRS-2"]
    widget = (await api.get(f"{URL}/open-orders", params={"project_id": refs["project"]})).json()
    assert (widget["count"], widget["overdue"], widget["gross"]) == (1, 0, None)
    assert widget["items"][0]["order"]["id"] == order["id"]
    again = {"quote_id": quote["id"], "order_date": "2026-12-13"}
    assert (await api.post(f"{URL}/orders", json=again)).status_code == 403

    # an order with deliveries cannot be cancelled (veto rolls the cancel back)
    await login(api, "approver@example.com")
    veto = await api.post(f"/api/v1/documents/{doc['id']}/cancel", json={"reason": "yanlış"})
    assert veto.json()["detail"]["code"] == "order_has_deliveries"
    audit = await session.scalars(
        select(AuditLog.action).where(AuditLog.entity == "procurement_delivery")
    )
    assert list(audit) == ["insert", "insert"]


async def test_direct_order(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    refs = await _refs(session, actors)
    await _users(session, actors)
    await login(api, "buyer@example.com")
    line = {"description": "Hazır beton C30", "quantity": "8", "unit": "m3",
            "unit_price": "3100.5", "cost_code_id": refs["code"]}  # fmt: skip
    body = {"project_id": refs["project"], "party_id": refs["b"], "order_date": "2026-12-13",
            "lines": [line]}  # fmt: skip
    created = await api.post(f"{URL}/orders", json=body)
    assert created.status_code == 201, created.text
    oid = created.json()["order"]["id"]
    assert created.json()["order"]["gross"] == "29764.80"  # 24804.00 + 4960.80
    replaced = await api.patch(f"{URL}/orders/{oid}", json={"lines": [line | {"quantity": "1"}]})
    assert replaced.json()["order"]["net"] == "3100.50"
    doc = (await api.post(f"{URL}/orders/{oid}/submit")).json()
    cancelled = await api.post(
        f"/api/v1/documents/{doc['id']}/cancel", json={"reason": "vazgeçildi"}
    )
    assert cancelled.json()["status"] == "cancelled", cancelled.text
    listed = (await api.get(f"{URL}/orders", params={"status": "cancelled"})).json()
    assert [o["id"] for o in listed["items"]] == [oid]

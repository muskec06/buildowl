from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.models import AuditLog, Party
from buildowl.core.modules import set_module_enabled
from buildowl.core.orgtime import local_today
from buildowl.modules.supplier.service import validity
from tests.db.fixtures import login

pytestmark = pytest.mark.db
URL = "/api/v1/supplier"


def test_validity() -> None:
    today = date(2026, 12, 11)
    assert validity(None, today) == "open"
    assert validity(date(2026, 12, 10), today) == "expired"
    assert validity(today, today) == "expiring"
    assert validity(today + timedelta(days=30), today) == "expiring"
    assert validity(today + timedelta(days=31), today) == "valid"


async def _party(session: AsyncSession, actors: dict[str, Any], name: str, *roles: str) -> str:
    party = Party(org_id=actors["project"].org_id, name=name, roles=list(roles))
    session.add(party)
    await session.flush()
    return str(party.id)


async def test_supplier_card(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    pid = await _party(session, actors, "Örnek Tedarikçi", "supplier")
    other = await _party(session, actors, "Örnek Taşeron 1", "subcontractor")
    today = await local_today(session, actors["project"].org_id)
    await login(api, "admin@example.com")

    profile = await api.put(f"{URL}/suppliers/{pid}/profile", json={
        "tax_office": "Örnek VD", "iban": "tr00 0000 0000 0000 0000 0000 00",
        "categories": ["Beton", "beton", "Demir"],
    })  # fmt: skip
    assert profile.status_code == 200, profile.text
    assert profile.json()["iban"] == "TR000000000000000000000000"
    assert profile.json()["categories"] == ["Beton", "Demir"]
    bad = await api.put(f"{URL}/suppliers/{pid}/profile", json={"iban": "12"})
    assert bad.status_code == 422

    contact = (await api.post(f"{URL}/suppliers/{pid}/contacts",
                              json={"name": "Örnek Kişi", "title": "Satış"})).json()  # fmt: skip
    edited = await api.put(f"{URL}/contacts/{contact['id']}", json={"name": "Örnek Kişi",
                                                                    "phone": "0555"})  # fmt: skip
    assert (edited.json()["phone"], edited.json()["title"]) == ("0555", None)

    expired = {"kind": "insurance", "valid_until": (today - timedelta(days=1)).isoformat()}
    soon = {"kind": "tax_certificate", "valid_until": (today + timedelta(days=5)).isoformat()}
    for doc in (expired, soon, {"kind": "other"}):
        assert (await api.post(f"{URL}/suppliers/{pid}/documents", json=doc)).status_code == 201
    wrong = await api.post(f"{URL}/suppliers/{pid}/documents", json={
        "kind": "other", "issued_on": "2026-02-01", "valid_until": "2026-01-01"})  # fmt: skip
    assert wrong.json()["detail"]["code"] == "document_dates"

    detail = (await api.get(f"{URL}/suppliers/{pid}")).json()
    assert [d["validity"] for d in detail["documents"]] == ["expired", "expiring", "open"]
    assert [c["name"] for c in detail["contacts"]] == ["Örnek Kişi"]
    assert detail["profile"]["tax_office"] == "Örnek VD"

    rows = (await api.get(f"{URL}/suppliers")).json()
    mine = next(r for r in rows if r["party_id"] == pid)
    assert (mine["expired_documents"], mine["expiring_documents"]) == (1, 1)
    by_cat = (await api.get(f"{URL}/suppliers", params={"category": "BETON"})).json()
    assert [r["party_id"] for r in by_cat] == [pid]
    by_role = (await api.get(f"{URL}/suppliers", params={"role": "subcontractor"})).json()
    assert other in [r["party_id"] for r in by_role] and pid not in [r["party_id"] for r in by_role]
    flagged = (await api.get(f"{URL}/suppliers", params={"documents": "expired"})).json()
    assert [r["party_id"] for r in flagged] == [pid]
    found = (await api.get(f"{URL}/suppliers", params={"q": "tedarik"})).json()
    assert [r["party_id"] for r in found] == [pid]
    assert (await api.get(f"{URL}/categories")).json() == ["Beton", "Demir"]

    assert (await api.delete(f"{URL}/contacts/{contact['id']}")).status_code == 204
    assert (await api.get(f"{URL}/suppliers/{pid}")).json()["contacts"] == []
    actions = await session.scalars(
        select(AuditLog.action).where(AuditLog.entity == "supplier_contact")
    )
    assert sorted(actions) == ["delete", "insert", "update"]


async def test_permissions_and_module_switch(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    pid = await _party(session, actors, "Örnek Tedarikçi", "supplier")
    await login(api, "pm@example.com")  # project role only: no supplier permission
    assert (await api.get(f"{URL}/suppliers")).status_code == 403
    assert (await api.put(f"{URL}/suppliers/{pid}/profile", json={})).status_code == 403

    await set_module_enabled(session, actors["project"].org_id, "supplier", False)
    await login(api, "admin@example.com")
    assert (await api.get(f"{URL}/suppliers")).status_code == 404


PDF = b"%PDF-1.7\n% vergi levhasi\n"


async def test_document_files(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    pid = await _party(session, actors, "Örnek Tedarikçi", "supplier")
    await login(api, "admin@example.com")
    doc = (
        await api.post(f"{URL}/suppliers/{pid}/documents", json={"kind": "tax_certificate"})
    ).json()
    target = {"entity": "supplier.document", "entity_id": doc["id"]}
    up = await api.post("/api/v1/files", files={"file": ("levha.pdf", PDF)}, data=target)
    assert up.status_code == 201, up.text
    assert (up.json()["entity"], up.json()["project_id"]) == ("supplier.document", None)
    listed = (await api.get("/api/v1/files", params=target)).json()
    assert [f["filename"] for f in listed] == ["levha.pdf"]
    assert (await api.get(f"/api/v1/files/{listed[0]['id']}/content")).content == PDF

    refused = await api.delete(f"{URL}/documents/{doc['id']}")
    assert refused.json()["detail"]["code"] == "document_has_files"
    missing = await api.post("/api/v1/files", files={"file": ("x.pdf", PDF)},
                             data={"entity": "supplier.document", "entity_id": pid})  # fmt: skip
    assert missing.status_code == 404
    unknown = await api.get("/api/v1/files", params={"entity": "nope.thing", "entity_id": pid})
    assert unknown.status_code == 404

    await login(api, "pm@example.com")  # no supplier.read
    assert (await api.get("/api/v1/files", params=target)).status_code == 403
    await login(api, "admin@example.com")
    assert (await api.delete(f"/api/v1/files/{listed[0]['id']}")).status_code == 204
    assert (await api.delete(f"{URL}/documents/{doc['id']}")).status_code == 204

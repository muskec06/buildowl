"""The audit log screen: who may see it, what it says and what it never shows."""

from __future__ import annotations

from io import BytesIO
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient
from openpyxl import load_workbook
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.audit import acting_as
from buildowl.core.audit_log import _readable  # pyright: ignore[reportPrivateUsage]
from buildowl.core.db import Base
from buildowl.core.models import AuditLog, CostCode, Org, Party
from buildowl.core.orgtime import local_today
from tests.db.approval_fixtures import submitted
from tests.db.fixtures import login

pytestmark = pytest.mark.db
URL = "/api/v1/admin/audit"


async def _get(api: AsyncClient, **params: Any) -> dict[str, Any]:
    got = await api.get(URL, params=params)
    assert got.status_code == 200, got.text
    return got.json()


async def test_only_administrators_see_it(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    await login(api, "pm@example.com")
    for path in (URL, f"{URL}/types", f"{URL}.xlsx"):
        assert (await api.get(path)).status_code == 403


async def test_entries_name_people_and_records(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    org_id, admin = actors["project"].org_id, actors["admin"].user_id
    doc = await submitted(session, actors, "1000.00")
    with acting_as(admin):
        parent = CostCode(org_id=org_id, code="X1", name="Örnek üst kod")
        session.add(parent)
        await session.flush()
        child = CostCode(org_id=org_id, code="X2", name="Örnek alt kod", parent_id=parent.id)
        party = Party(org_id=org_id, name="Örnek Firma")
        session.add_all([child, party])
        await session.flush()
        party.phone = "0212 000 00 00"
        await session.flush()
        await session.delete(party)
        await session.flush()
    await login(api, "admin@example.com")

    found = (await _get(api, entity="core_party", entity_id=str(party.id)))["items"]
    assert [e["action"] for e in found] == ["delete", "update", "insert"]
    assert {e["user"] for e in found} == {"admin"}
    assert found[0]["subject"] == found[2]["subject"] == "Örnek Firma"  # though it is gone
    assert found[1]["changes"] == [{"field": "phone", "old": None, "new": "0212 000 00 00"}]
    code = (await _get(api, entity="core_cost_code", entity_id=str(child.id)))["items"][0]
    assert {"field": "parent_id", "old": None, "new": "Örnek üst kod"} in code["changes"]
    entry = (await _get(api, entity="core_document", entity_id=str(doc.id)))["items"][0]
    assert entry["subject"] == doc.number
    assert str(doc.entity_id) in entry["path"]


async def test_filters_and_pages(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    org = await session.get_one(Org, actors["project"].org_id)
    other = Org(slug="yabanci", name="Örnek Yabancı")
    session.add(other)
    await session.flush()
    with acting_as(actors["admin"].user_id):
        session.add_all([Party(org_id=org.id, name=f"Örnek {i}") for i in range(5)])
        session.add(Party(org_id=other.id, name="Örnek Yabancı Firma"))
        await session.flush()
    await login(api, "admin@example.com")

    names: list[str] = []
    after: dict[str, str] = {}
    while True:
        page = await _get(api, entity="core_party", limit=2, **after)
        names += [e["subject"] for e in page["items"]]
        if page["next_cursor"] is None:
            break
        after = {"cursor": page["next_cursor"]}
    # Each once, none of the other organization.
    assert sorted(n for n in names if n != "Taşeron") == [f"Örnek {i}" for i in range(5)]
    assert "Örnek Yabancı Firma" not in names

    today = (await local_today(session, org.id)).isoformat()
    params = {"entity": "core_party", "user_id": str(actors["admin"].user_id)}
    assert len((await _get(api, **params, date_from=today, date_to=today))["items"]) == 5
    assert (await _get(api, **params, date_to="2020-01-01"))["items"] == []
    assert (await _get(api, entity="core_party", user_id=str(actors["pm"].user_id)))["items"] == []
    for bad in ("x", "MjAyNg", "!"):
        assert (await api.get(URL, params={"cursor": bad})).status_code == 409


async def test_secrets_stay_hidden(
    api: AsyncClient, session: AsyncSession, actors: dict[str, Any]
) -> None:
    """Even when an entry holds one, e.g. written before the column was marked secret."""
    org_id = actors["project"].org_id
    session.add(AuditLog(
        org_id=org_id, action="update", entity="core_user", entity_id=str(actors["pm"].user_id),
        changes={"password_hash": ["eski-gizli", "yeni-gizli"], "locale": ["tr", "en"]},
    ))  # fmt: skip
    await session.flush()
    await login(api, "admin@example.com")
    got = await api.get(URL, params={"entity": "core_user", "limit": 200})
    assert "gizli" not in got.text
    assert {"field": "password_hash", "old": "***", "new": "***"} in [
        c for e in got.json()["items"] for c in e["changes"]
    ]


async def test_excel(api: AsyncClient, session: AsyncSession, actors: dict[str, Any]) -> None:
    with acting_as(actors["admin"].user_id):
        session.add(Party(org_id=actors["project"].org_id, name="=Örnek Firma"))
        await session.flush()
    await login(api, "admin@example.com")
    got = await api.get(
        f"{URL}.xlsx", params={"entity": "core_party", "columns": ["user", "entity", "subject"]}
    )
    assert got.status_code == 200, got.text
    sheet = load_workbook(BytesIO(got.content)).active
    assert sheet is not None
    cells = [[c.value for c in row] for row in sheet.iter_rows()]
    assert ["Kişi", "Kayıt türü", "Kayıt"] in cells
    assert any(row[:2] == ["admin", "Firma"] for row in cells)


def test_values_are_written_as_people_write_them() -> None:
    zone = ZoneInfo("Europe/Istanbul")

    def text(entity: str, field: str, value: str, lang: str = "tr") -> str:
        return _readable(Base.metadata.tables.get(entity), field, value, zone, lang)

    assert text("core_user", "last_login_at", "2026-12-23T07:39:15.906275+00:00") == (
        "23.12.2026 10:39"
    )
    assert text("contract_contract", "contract_date", "2026-12-01") == "01.12.2026"
    assert text("contract_contract", "amount", "1234567.80") == "1.234.567,80"
    assert text("contract_contract", "amount", "1234567.80", "en") == "1,234,567.80"
    assert text("contract_contract", "amount", "bozuk") == "bozuk"
    assert text("core_document", "status", "draft") == "Taslak"
    assert text("eski_tablo", "alan", "2026-12-01") == "2026-12-01"

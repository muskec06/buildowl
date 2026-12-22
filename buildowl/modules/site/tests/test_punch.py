from __future__ import annotations

import io
from typing import Any

import pytest
from httpx import AsyncClient
from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.models import Location, Party
from buildowl.core.users import create_user
from tests.db.fixtures import login

pytestmark = pytest.mark.db
URL = "/api/v1/site/punch"


async def _photo(api: AsyncClient, project: str, color: str) -> str:
    out = io.BytesIO()
    Image.new("RGB", (40, 30), color).save(out, "JPEG")
    up = await api.post("/api/v1/site/photos", files={"file": (f"{color}.jpg", out.getvalue())},
                        data={"project_id": project})  # fmt: skip
    assert up.status_code == 201, up.text
    return up.json()["id"]


async def _site_user(session: AsyncSession, org_id: Any) -> None:
    await create_user(
        session, org_id, email="site@example.com", display_name="Örnek Şef",
        password="uzun-ve-guclu-parola", org_roles=("site",),
    )  # fmt: skip


async def test_punch_flow(api: AsyncClient, actors: dict[str, Any], session: AsyncSession) -> None:
    project = str(actors["project"].id)
    org_id = actors["project"].org_id
    party = Party(org_id=org_id, name="Örnek Taşeron Boya")
    place = Location(
        org_id=org_id, project_id=actors["project"].id, code="B3", name="B blok 3. kat"
    )
    session.add_all([party, place])
    await session.flush()
    await _site_user(session, org_id)
    await login(api, "site@example.com")

    defect = await _photo(api, project, "red")
    body = {"project_id": project, "title": "Örnek: duvar boyası kabarmış",
            "party_id": str(party.id), "location_id": str(place.id), "due_date": "2026-12-01",
            "photo_ids": [defect]}  # fmt: skip
    created = await api.post(URL, json=body, headers={"Idempotency-Key": "p-1"})
    assert created.status_code == 201, created.text
    item = created.json()["item"]
    pid = item["id"]
    assert (item["code"], item["status"], item["party_name"]) == ("EI-0001", "open", party.name)
    assert item["overdue"] is True and item["photo_count"] == 1
    assert item["transitions"] == ["resolved"]  # site staff cannot close
    assert created.json()["photos"][0]["stage"] == "open"
    second = await api.post(URL, json={"project_id": project, "title": "Örnek: priz kapağı yok"})
    assert second.json()["item"]["code"] == "EI-0002"

    # A linked photo stays.
    assert (await api.delete(f"/api/v1/site/photos/{defect}")).json()["detail"]["code"] == (
        "photo_linked"
    )
    # Site staff report the fix with a photo; closing is not theirs.
    fix = await _photo(api, project, "green")
    resolved = await api.post(
        f"{URL}/{pid}/transition", json={"to": "resolved", "photo_ids": [fix]}
    )
    assert resolved.json()["item"]["status"] == "resolved", resolved.text
    assert [p["stage"] for p in resolved.json()["photos"]] == ["open", "resolved"]
    denied = await api.post(f"{URL}/{pid}/transition", json={"to": "closed"})
    assert denied.status_code == 403

    # The editor sends it back (needs a note), it is fixed again, then closed.
    await login(api, "editor@example.com")
    back = await api.post(f"{URL}/{pid}/transition", json={"to": "open"})
    assert back.json()["detail"]["code"] == "punch_note_required"
    back = await api.post(f"{URL}/{pid}/transition", json={"to": "open", "note": "Leke duruyor"})
    assert back.json()["item"]["status"] == "open"
    await api.post(f"{URL}/{pid}/transition", json={"to": "resolved"})
    closed = (await api.post(f"{URL}/{pid}/transition", json={"to": "closed"})).json()
    assert closed["item"]["status"] == "closed" and closed["item"]["overdue"] is False
    assert closed["item"]["can_edit"] is False and closed["item"]["transitions"] == ["open"]
    steps = [(e["from_status"], e["to_status"], e["note"]) for e in closed["events"]]
    assert steps == [
        (None, "open", None), ("open", "resolved", None), ("resolved", "open", "Leke duruyor"),
        ("open", "resolved", None), ("resolved", "closed", None),
    ]  # fmt: skip
    assert closed["events"][0]["actor_name"] == "Örnek Şef"

    patch = await api.patch(f"{URL}/{pid}", json={"title": "x"})
    assert patch.json()["detail"]["code"] == "punch_closed"
    invalid = await api.post(f"{URL}/{pid}/transition", json={"to": "resolved"})
    assert invalid.json()["detail"]["code"] == "punch_transition"

    listed = (await api.get(URL, params={"project_id": project})).json()["items"]
    assert [i["code"] for i in listed] == ["EI-0002", "EI-0001"]  # open before closed
    for params, codes in (
        ({"status": "closed"}, ["EI-0001"]),
        ({"party_id": str(party.id)}, ["EI-0001"]),
        ({"location_id": str(place.id)}, ["EI-0001"]),
        ({"overdue": "true"}, []),
    ):
        got = (await api.get(URL, params={"project_id": project, **params})).json()["items"]
        assert [i["code"] for i in got] == codes, params

    first = (await api.get(URL, params={"project_id": project, "limit": 1})).json()
    assert [i["code"] for i in first["items"]] == ["EI-0002"]
    page = {"project_id": project, "limit": 1, "cursor": first["next_cursor"]}
    rest = (await api.get(URL, params=page)).json()
    assert [i["code"] for i in rest["items"]] == ["EI-0001"] and rest["next_cursor"] is None


async def test_punch_rules(api: AsyncClient, actors: dict[str, Any], session: AsyncSession) -> None:
    project = str(actors["project"].id)
    await login(api, "editor@example.com")
    for bad in ({"title": ""}, {"title": "x" * 201}, {"title": "a", "extra": 1},
                {"title": "a", "photo_ids": [project] * 11}):  # fmt: skip
        assert (await api.post(URL, json={"project_id": project, **bad})).status_code == 422, bad
    for ref in ("party_id", "location_id", "work_item_id", "photo_ids"):
        value: Any = [project] if ref == "photo_ids" else project
        response = await api.post(URL, json={"project_id": project, "title": "a", ref: value})
        assert response.json()["detail"]["code"] == "invalid_reference", ref
    item = (await api.post(URL, json={"project_id": project, "title": "Örnek: kapı kolu"})).json()
    pid = item["item"]["id"]
    closed = await api.post(f"{URL}/{pid}/transition", json={"to": "closed"})
    assert closed.json()["item"]["status"] == "closed"  # straight from open
    reopen = await api.post(
        f"{URL}/{pid}/transition", json={"to": "open", "note": "Tekrar bozuldu"}
    )
    assert reopen.json()["item"]["status"] == "open"
    patched = await api.patch(
        f"{URL}/{pid}", json={"due_date": "2027-01-15", "description": "ayrıntı"}
    )
    assert patched.json()["item"]["due_date"] == "2027-01-15"

    await create_user(
        session, actors["project"].org_id, email="viewer@example.com", display_name="v",
        password="uzun-ve-guclu-parola", org_roles=("viewer",),
    )  # fmt: skip
    await login(api, "viewer@example.com")
    assert (await api.get(f"{URL}/{pid}")).json()["item"]["transitions"] == []
    assert (await api.post(URL, json={"project_id": project, "title": "a"})).status_code == 403
    assert (await api.patch(f"{URL}/{pid}", json={"title": "b"})).status_code == 403

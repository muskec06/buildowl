from __future__ import annotations

import io
from typing import Any

import pytest
from httpx import AsyncClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.models import AuditLog, Party
from buildowl.core.users import create_user
from tests.db.fixtures import login

pytestmark = pytest.mark.db
URL = "/api/v1/site/reports"


def _report(project: str, day: str, **extra: Any) -> dict[str, Any]:
    return {
        "project_id": project, "report_date": day, "weather": "rainy", "temp_min": 4,
        "temp_max": 11, "work_done": "Örnek: B blok 3. kat döşeme betonu", "obstacles": None,
        "crew": [{"trade": "Kalıpçı", "headcount": 6}, {"trade": "Demirci", "headcount": 4}],
        "equipment": [{"name": "Beton pompası", "quantity": 1}],
    } | extra  # fmt: skip


async def test_daily_report_flow(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    project = str(actors["project"].id)
    org_id = actors["project"].org_id
    party = Party(org_id=org_id, name="Örnek Taşeron Kalıp")
    session.add(party)
    await session.flush()
    await create_user(
        session, org_id, email="site@example.com", display_name="Örnek Şef",
        password="uzun-ve-guclu-parola", org_roles=("site",),
    )  # fmt: skip
    await login(api, "site@example.com")

    # Photos of the day (org-local, Europe/Istanbul) appear in the day view; others do not.
    for i, stamp in enumerate(
        ("2026:12:10 08:15:00", "2026:12:10 23:30:00", "2026:12:11 00:30:00")
    ):
        exif = Image.Exif()
        exif.get_ifd(0x8769)[0x9003] = stamp
        out = io.BytesIO()
        Image.new("RGB", (64, 48), ("red", "green", "blue")[i]).save(
            out, "JPEG", exif=exif.tobytes()
        )
        up = await api.post("/api/v1/site/photos", files={"file": (f"{i}.jpg", out.getvalue())},
                            data={"project_id": project})  # fmt: skip
        assert up.status_code == 201, up.text

    crew = [{"trade": "Kalıpçı", "party_id": str(party.id), "headcount": 6},
            {"trade": "Demirci", "headcount": 4}]  # fmt: skip
    created = await api.post(URL, json=_report(project, "2026-12-10", crew=crew),
                             headers={"Idempotency-Key": "r-1"})  # fmt: skip
    assert created.status_code == 201, created.text
    body = created.json()
    rid = body["report"]["id"]
    assert (body["report"]["headcount"], body["report"]["equipment_count"]) == (10, 1)
    assert [c["trade"] for c in body["crew"]] == ["Kalıpçı", "Demirci"]
    assert body["crew"][0]["party_id"] == str(party.id)
    assert body["document"]["status"] == "draft"
    assert [p["taken_at"][:16] for p in body["photos"]] == ["2026-12-10T05:15", "2026-12-10T20:30"]

    # Same day again: refused; same key: replayed.
    again = await api.post(URL, json=_report(project, "2026-12-10"))
    assert again.json()["detail"]["code"] == "report_exists"
    replay = await api.post(URL, json=_report(project, "2026-12-10", crew=crew),
                            headers={"Idempotency-Key": "r-1"})  # fmt: skip
    assert replay.headers.get("Idempotent-Replay") == "true"

    patched = await api.patch(f"{URL}/{rid}", json={"obstacles": "Öğleden sonra yağmur",
                                                   "equipment": []})  # fmt: skip
    got = patched.json()
    assert got["report"]["obstacles"] == "Öğleden sonra yağmur"
    assert got["equipment"] == [] and len(got["crew"]) == 2
    assert got["report"]["weather"] == "rainy"
    bad = await api.patch(f"{URL}/{rid}", json={"temp_min": 20})
    assert bad.json()["detail"]["code"] == "temp_order"

    doc = (await api.post(f"{URL}/{rid}/submit")).json()
    assert doc["status"] == "pending" and doc["number"].startswith("GNR-")
    assert (await api.patch(f"{URL}/{rid}", json={"note": "x"})).status_code == 409
    await login(api, "admin@example.com")
    approved = await api.post(f"/api/v1/documents/{doc['id']}/approve", json={})
    assert approved.json()["status"] == "approved", approved.text

    listed = (await api.get(URL, params={"project_id": project})).json()["items"]
    assert [(r["report_date"], r["status"], r["headcount"]) for r in listed] == [
        ("2026-12-10", "approved", 10)
    ]
    assert (
        await api.get(URL, params={"project_id": project, "date_from": "2026-12-11"})
    ).json() == {"items": [], "next_cursor": None}

    params = {"project_id": project, "before": "2026-12-11"}
    previous = (await api.get(f"{URL}/previous", params=params)).json()
    assert previous["report"]["id"] == rid and len(previous["crew"]) == 2
    none = await api.get(f"{URL}/previous", params={"project_id": project, "before": "2026-12-10"})
    assert none.json() is None

    # Approved: a correction cancels it, then a new report for the same day is allowed.
    cancel = await api.post(f"/api/v1/documents/{doc['id']}/cancel", json={"reason": "düzeltme"})
    assert cancel.json()["status"] == "cancelled", cancel.text
    fresh = await api.post(URL, json=_report(project, "2026-12-10"))
    assert fresh.status_code == 201
    audit = await session.scalars(
        select(AuditLog.entity).where(AuditLog.entity.in_(("site_daily_crew", "site_daily_report")))
    )
    assert {"site_daily_crew", "site_daily_report"} <= set(audit)


async def test_daily_report_rules(
    api: AsyncClient, actors: dict[str, Any], session: AsyncSession
) -> None:
    project = str(actors["project"].id)
    await create_user(
        session, actors["project"].org_id, email="viewer@example.com", display_name="v",
        password="uzun-ve-guclu-parola", org_roles=("viewer",),
    )  # fmt: skip
    await login(api, "viewer@example.com")
    assert (await api.post(URL, json=_report(project, "2026-12-10"))).status_code == 403
    assert (await api.get(URL, params={"project_id": project})).status_code == 200
    await login(api, "editor@example.com")
    for bad in (
        {"weather": "hail"},
        {"temp_min": 30, "temp_max": 10},
        {"temp_min": -100},
        {"crew": [{"trade": "Kalıpçı", "headcount": 0}]},
        {"crew": [{"trade": "", "headcount": 1}]},
        {"extra": 1},
    ):
        response = await api.post(URL, json=_report(project, "2026-12-10", **bad))
        assert response.status_code == 422, bad
    foreign = await api.post(URL, json=_report(
        project, "2026-12-10", crew=[{"trade": "X", "headcount": 1, "party_id": project}]
    ))  # fmt: skip
    assert foreign.json()["detail"]["code"] == "invalid_reference"
    empty = await api.post(URL, json={"project_id": project, "report_date": "2026-12-09"})
    assert empty.status_code == 201
    assert empty.json()["report"]["headcount"] == 0

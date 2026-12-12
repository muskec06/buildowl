from __future__ import annotations

import io
from datetime import UTC, datetime
from typing import Any

import pytest
from httpx import AsyncClient
from PIL import Image
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.models import Attachment, AuditLog, CostCode, Location, Project, WorkItem
from buildowl.core.users import create_user
from buildowl.modules.site.schemas import normalize_tags
from tests.db.fixtures import login

pytestmark = pytest.mark.db
URL = "/api/v1/site/photos"


def _jpeg(color: str = "red", exif_time: str | None = None) -> bytes:
    img = Image.new("RGB", (800, 600), color)
    exif = Image.Exif()
    if exif_time:
        exif.get_ifd(0x8769)[0x9003] = exif_time
    out = io.BytesIO()
    img.save(out, format="JPEG", exif=exif.tobytes())
    return out.getvalue()


async def _refs(session: AsyncSession, actors: dict[str, Any]) -> dict[str, str]:
    project = actors["project"]
    code = await session.scalar(select(CostCode).where(CostCode.org_id == project.org_id).limit(1))
    assert code is not None
    loc = Location(org_id=project.org_id, project_id=project.id, code="B1", name="Örnek Blok")
    item = WorkItem(org_id=project.org_id, project_id=project.id, code="1.1", name="Örnek kalıp")
    session.add_all([loc, item])
    await session.flush()
    return {"project": str(project.id), "code": str(code.id), "loc": str(loc.id),
            "item": str(item.id), "code_code": code.code}  # fmt: skip


async def _upload(api: AsyncClient, data: bytes, form: dict[str, Any], **headers: str) -> Any:
    return await api.post(URL, files={"file": ("IMG_0001.jpg", data, "image/jpeg")}, data=form,
                          headers=headers)  # fmt: skip


def test_normalize_tags() -> None:
    assert normalize_tags([" İskele  Kurulumu ", "ISIK", "iskele kurulumu", ""]) == [
        "iskele kurulumu", "ısık",
    ]  # fmt: skip
    with pytest.raises(ValueError, match="at most"):
        normalize_tags([f"t{i}" for i in range(11)])


async def test_photo_flow(api: AsyncClient, actors: dict[str, Any], session: AsyncSession) -> None:
    refs = await _refs(session, actors)
    await login(api, "editor@example.com")
    form = {"project_id": refs["project"], "location_id": refs["loc"],
            "work_item_id": refs["item"], "cost_code_id": refs["code"],
            "tags": ["Kalıp", "beton"], "note": "Örnek not"}  # fmt: skip
    created = await _upload(api, _jpeg(exif_time="2026:12:10 14:30:00"), form,
                            **{"Idempotency-Key": "photo-1"})  # fmt: skip
    assert created.status_code == 201, created.text
    photo = created.json()
    project = await session.get(Project, actors["project"].id)
    assert project is not None
    # EXIF local time (Europe/Istanbul) → UTC; fixed file name from project code and time.
    assert photo["taken_at"] == "2026-12-10T11:30:00Z"
    assert photo["filename"] == f"{project.code}_20261210-143000_{photo['id'][:8]}.jpg"
    assert photo["tags"] == ["kalıp", "beton"] and photo["can_edit"] is True
    assert photo["has_thumbnail"] and (photo["width"], photo["height"]) == (800, 600)
    assert photo["uploader_name"] == "editor"

    # The stored file explains itself: project, cost code, uploader in EXIF.
    content = await api.get(f"/api/v1/files/{photo['attachment_id']}/content")
    exif = Image.open(io.BytesIO(content.content)).getexif()
    assert f"project={project.code}" in exif[0x010E]
    assert f"cost_code={refs['code_code']}" in exif[0x010E]
    assert exif[0x013B] == "editor"
    thumb = await api.get(f"/api/v1/files/{photo['attachment_id']}/thumbnail")
    assert thumb.status_code == 200

    # Same key replays; same bytes with a new key find the existing photo (200).
    replay = await _upload(api, _jpeg(exif_time="2026:12:10 14:30:00"), form,
                           **{"Idempotency-Key": "photo-1"})  # fmt: skip
    assert replay.headers.get("Idempotent-Replay") == "true"
    again = await _upload(api, _jpeg(exif_time="2026:12:10 14:30:00"), form)
    assert (again.status_code, again.json()["id"]) == (200, photo["id"])

    # No EXIF: the client's taken_at is used.
    second = await _upload(api, _jpeg("blue"), {"project_id": refs["project"],
                                                "taken_at": "2026-12-11T08:00:00+03:00",
                                                "tags": ["beton"]})  # fmt: skip
    assert second.json()["taken_at"] == "2026-12-11T05:00:00Z", second.text

    pid = refs["project"]
    listed = (await api.get(URL, params={"project_id": pid, "limit": 1})).json()
    assert [p["id"] for p in listed["items"]] == [second.json()["id"]]
    rest = (await api.get(URL, params={"project_id": pid, "cursor": listed["next_cursor"]})).json()
    assert [p["id"] for p in rest["items"]] == [photo["id"]] and rest["next_cursor"] is None
    for params, expected in (
        ({"tag": "Beton"}, 2),
        ({"tag": "kalıp"}, 1),
        ({"location_id": refs["loc"]}, 1),
        ({"work_item_id": refs["item"]}, 1),
        ({"cost_code_id": refs["code"]}, 1),
        ({"date_from": "2026-12-11"}, 1),
        ({"date_to": "2026-12-10"}, 1),
        ({"date_from": "2026-12-12"}, 0),
    ):
        got = (await api.get(URL, params={"project_id": pid} | params)).json()["items"]
        assert len(got) == expected, params

    patched = await api.patch(f"{URL}/{photo['id']}", json={"tags": ["Döşeme"], "note": None,
                                                           "location_id": None})  # fmt: skip
    body = patched.json()
    assert (body["tags"], body["note"], body["location_id"]) == (["döşeme"], None, None)
    assert body["work_item_id"] == refs["item"]

    # Photo files are removed through the site API only.
    generic = await api.delete(f"/api/v1/files/{photo['attachment_id']}")
    assert generic.json()["detail"]["code"] == "attachment_managed"
    assert (await api.delete(f"{URL}/{photo['id']}")).status_code == 204
    await session.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))
    assert await session.get(Attachment, photo["attachment_id"]) is None
    assert (await api.get(f"{URL}/{photo['id']}")).status_code == 404
    audit = await session.scalars(select(AuditLog.action).where(AuditLog.entity == "site_photo"))
    assert sorted(set(audit)) == ["delete", "insert", "update"]


async def test_photo_rules(api: AsyncClient, actors: dict[str, Any], session: AsyncSession) -> None:
    refs = await _refs(session, actors)
    org_id = actors["project"].org_id
    for name, roles in (("site", ("site",)), ("site2", ("site",)), ("viewer", ("viewer",))):
        await create_user(
            session, org_id, email=f"{name}@example.com", display_name=name,
            password="uzun-ve-guclu-parola", org_roles=roles,
        )  # fmt: skip
    pid = refs["project"]
    await login(api, "viewer@example.com")
    assert (await _upload(api, _jpeg(), {"project_id": pid})).status_code == 403
    await login(api, "site@example.com")
    pdf = await api.post(URL, files={"file": ("a.pdf", b"%PDF-1.4 x")}, data={"project_id": pid})
    assert pdf.status_code == 415
    other = Project(org_id=org_id, code="P-2", name="Örnek ikinci proje")
    session.add(other)
    await session.flush()
    wrong = await _upload(api, _jpeg(), {"project_id": str(other.id), "location_id": refs["loc"]})
    assert wrong.json()["detail"]["code"] == "invalid_reference"
    bad_tags = await _upload(
        api, _jpeg(), {"project_id": pid, "tags": [f"t{i}" for i in range(11)]}
    )
    assert bad_tags.status_code == 422
    naive = await _upload(api, _jpeg(), {"project_id": pid, "taken_at": "2026-12-11T08:00:00"})
    assert naive.status_code == 422
    future = await _upload(api, _jpeg("green"), {"project_id": pid,
                                                 "taken_at": "2030-01-01T00:00:00Z"})  # fmt: skip
    assert future.json()["taken_at"] < datetime(2030, 1, 1, tzinfo=UTC).isoformat()
    own = (await _upload(api, _jpeg(), {"project_id": pid})).json()

    await login(api, "site2@example.com")
    assert (await api.get(f"{URL}/{own['id']}")).json()["can_edit"] is False
    assert (await api.patch(f"{URL}/{own['id']}", json={"tags": []})).status_code == 403
    assert (await api.delete(f"{URL}/{own['id']}")).status_code == 403
    await login(api, "viewer@example.com")
    assert len((await api.get(URL, params={"project_id": pid})).json()["items"]) == 2
    await login(api, "editor@example.com")  # site.photo.manage
    assert (await api.delete(f"{URL}/{own['id']}")).status_code == 204

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from decimal import Decimal
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.app import create_app
from buildowl.core import antivirus, files
from buildowl.core import documents as docs
from buildowl.core.api.deps import get_session
from buildowl.core.context import NotFound, PermissionDenied, ServiceContext
from buildowl.core.models import Org, Party, Project
from buildowl.core.modules import load_modules
from buildowl.core.seed import seed
from buildowl.core.storage import MemoryStore
from buildowl.core.users import create_user
from buildowl.modules.contract import service
from buildowl.modules.contract.schemas import ClaimCreate, ContractCreate
from tests.core.test_antivirus import EICAR, clamd
from tests.core.test_storage_filetypes import jpeg_with_exif

pytestmark = pytest.mark.db
PASSWORD = "uzun-ve-guclu-parola"
PDF = b"%PDF-1.7\n% hakedis eki\n"


@pytest.fixture
async def env(session: AsyncSession) -> dict[str, Any]:
    load_modules()
    result = await seed(session)
    party = Party(org_id=result.org.id, name="Taşeron")
    session.add(party)
    await session.flush()
    editor = ServiceContext(
        org_id=result.org.id,
        user_id=uuid.uuid4(),
        org_permissions=frozenset(
            {
                "contract.read",
                "contract.write",
                "contract.claim.write",
                "core.files.read",
                "core.files.write",
            }
        ),
    )
    contract = await service.create_contract(
        session, editor,
        ContractCreate(project_id=result.project.id, number="1", party_id=party.id,
                       amount=Decimal("1000.00")),
    )  # fmt: skip
    claim = await service.record_claim(
        session, editor, contract.id, ClaimCreate(period_end="2026-11-30", gross="100.00")
    )
    doc = await docs.get_document(session, editor, "contract.claim", claim.id)
    return {"org": result.org, "project": result.project, "editor": editor, "doc": doc}


async def test_upload_dedupe_list_read_delete(session: AsyncSession, env: dict[str, Any]) -> None:
    store, ctx, doc = MemoryStore(), env["editor"], env["doc"]
    a = await files.upload(session, ctx, store, filename="C:\\scan\\fatura.pdf", data=PDF,
                           document_id=doc.id)  # fmt: skip
    again = await files.upload(session, ctx, store, filename="baska.pdf", data=PDF,
                               document_id=doc.id)  # fmt: skip
    assert again.id == a.id and a.filename == "fatura.pdf" and a.project_id == doc.project_id
    project_level = await files.upload(
        session, ctx, store, filename="fatura.pdf", data=PDF, project_id=env["project"].id
    )
    assert project_level.storage_key == a.storage_key and len(store.objects) == 1

    photo = await files.upload(session, ctx, store, filename="saha.jpg", data=jpeg_with_exif(),
                               document_id=doc.id)  # fmt: skip
    assert photo.thumbnail_key and photo.latitude == Decimal("41.010000")
    listed = await files.list_attachments(session, ctx, document_id=doc.id)
    assert [x.filename for x in listed] == ["fatura.pdf", "saha.jpg"]
    assert [
        x.id for x in await files.list_attachments(session, ctx, project_id=env["project"].id)
    ] == [project_level.id]
    _, data = await files.read(session, ctx, store, photo.id, thumbnail=True)
    assert data.startswith(b"\xff\xd8")

    assert await files.delete(session, ctx, a.id) == []  # bytes still used by project file
    orphans = await files.delete(session, ctx, project_level.id)
    assert orphans == [a.storage_key]
    await files.purge(store, orphans)
    assert a.storage_key not in store.objects


async def test_rules(session: AsyncSession, env: dict[str, Any], monkeypatch: Any) -> None:
    store, ctx, doc, org = MemoryStore(), env["editor"], env["doc"], env["org"]
    with pytest.raises(files.UnsupportedFile):
        await files.upload(session, ctx, store, filename="x.pdf", data=b"MZ", document_id=doc.id)
    monkeypatch.setenv("BUILDOWL_MAX_UPLOAD_MB", "0")
    with pytest.raises(files.FileTooLarge):
        await files.upload(session, ctx, store, filename="x.pdf", data=PDF, document_id=doc.id)
    monkeypatch.delenv("BUILDOWL_MAX_UPLOAD_MB")

    att = await files.upload(session, ctx, store, filename="x.pdf", data=PDF, document_id=doc.id)
    await docs.submit(session, ctx, doc)
    with pytest.raises(docs.DocumentLocked):  # submitted evidence cannot be removed
        await files.delete(session, ctx, att.id)
    # ...but more evidence can be added
    await files.upload(session, ctx, store, filename="ek.jpg", data=jpeg_with_exif(),
                       document_id=doc.id)  # fmt: skip

    reader = ServiceContext(org_id=org.id, org_permissions=frozenset({"contract.read"}))
    assert len(await files.list_attachments(session, reader, document_id=doc.id)) == 2
    with pytest.raises(PermissionDenied):
        await files.upload(session, reader, store, filename="y.pdf", data=PDF, document_id=doc.id)
    with pytest.raises(PermissionDenied):  # project files need core.files.read
        await files.list_attachments(session, reader, project_id=env["project"].id)

    other = Org(slug="baska", name="Başka")
    session.add(other)
    await session.flush()
    stranger = ServiceContext(org_id=other.id, org_permissions=ctx.org_permissions)
    with pytest.raises(NotFound):
        await files.read(session, stranger, store, att.id)


@pytest.fixture
async def client(session: AsyncSession) -> AsyncIterator[tuple[AsyncClient, MemoryStore]]:
    store = MemoryStore()
    app = create_app(store=store)

    async def override() -> AsyncIterator[AsyncSession]:
        yield session
        await session.flush()

    app.dependency_overrides[get_session] = override
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c:
        yield c, store


async def test_http_flow(
    session: AsyncSession, env: dict[str, Any], client: tuple[AsyncClient, MemoryStore]
) -> None:
    http, store = client
    org, project = env["org"], env["project"]
    await create_user(session, org.id, email="e@example.com", display_name="E",
                      password=PASSWORD, project_roles=((project.id, "editor"),))  # fmt: skip
    await create_user(session, org.id, email="s@example.com", display_name="S",
                      password=PASSWORD, org_roles=("site",))  # fmt: skip
    login = {"email": "e@example.com", "password": PASSWORD}
    assert (await http.post("/api/v1/auth/login", json=login)).status_code == 200

    up = await http.post(
        "/api/v1/files",
        files={"file": ("hakediş eki.pdf", PDF, "application/octet-stream")},
        data={"document_id": str(env["doc"].id)},
    )
    assert up.status_code == 201, up.text
    att = up.json()
    assert att["content_type"] == "application/pdf" and att["size"] == len(PDF)
    bad = await http.post("/api/v1/files", files={"file": ("a.pdf", b"MZ")},
                          data={"project_id": str(project.id)})  # fmt: skip
    assert bad.status_code == 415

    listed = await http.get("/api/v1/files", params={"document_id": str(env["doc"].id)})
    assert [x["id"] for x in listed.json()] == [att["id"]]
    got = await http.get(f"/api/v1/files/{att['id']}/content")
    assert got.content == PDF and got.headers["x-content-type-options"] == "nosniff"
    assert "filename*=UTF-8''hakedi%C5%9F%20eki.pdf" in got.headers["content-disposition"]
    assert (await http.get(f"/api/v1/files/{att['id']}/thumbnail")).status_code == 404

    # site role: no contract.read -> cannot see claim attachments
    await http.post("/api/v1/auth/logout")
    await http.post("/api/v1/auth/login", json={"email": "s@example.com", "password": PASSWORD})
    assert (await http.get(f"/api/v1/files/{att['id']}/content")).status_code == 403
    await http.post("/api/v1/auth/logout")

    await http.post("/api/v1/auth/login", json=login)
    assert (await http.delete(f"/api/v1/files/{att['id']}")).status_code == 204
    assert store.objects == {}  # purged after the response
    assert (await http.get(f"/api/v1/files/{att['id']}/content")).status_code == 404
    rows = await session.scalars(select(Project.id))
    assert project.id in list(rows)


async def test_infected_files_are_not_stored(
    env: dict[str, Any], session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = MemoryStore()
    project = env["project"].id

    async def upload(data: bytes) -> None:
        await files.upload(
            session, env["editor"], store, filename="ek.pdf", data=data, project_id=project
        )

    async with clamd() as address:
        monkeypatch.setenv("BUILDOWL_CLAMAV", address)
        with pytest.raises(antivirus.FileInfected):
            await upload(PDF + EICAR)
        await upload(PDF)
    with pytest.raises(antivirus.ScanUnavailable):  # the scanner is gone
        await upload(PDF + b"2")
    rows = await files.list_attachments(session, env["editor"], project_id=project)
    assert [r.size for r in rows] == [len(PDF)]

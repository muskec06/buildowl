from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import timedelta
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.app import create_app
from buildowl.core import documents as docs
from buildowl.core import notifications as notes
from buildowl.core.api.deps import get_session
from buildowl.core.db import utcnow
from buildowl.core.models import Notification, User
from buildowl.core.storage import MemoryStore
from tests.db.approval_fixtures import submitted

pytestmark = pytest.mark.db


async def _kinds(session: AsyncSession, ctx: Any) -> list[tuple[str, str]]:
    page = await notes.list_for_user(session, ctx)
    return [(n.kind, n.params["number"]) for n in page.items]


async def test_approval_notifications(session: AsyncSession, actors: dict[str, Any]) -> None:
    doc = await submitted(session, actors, "250000.00")  # two steps: pm, then gm
    pending = ("approval.pending", doc.number)
    assert await _kinds(session, actors["pm"]) == [pending]
    assert await _kinds(session, actors["both"]) == [pending]
    for who in ("editor", "gm", "admin"):  # preparer, wrong role, no role
        assert await _kinds(session, actors[who]) == []
    first = (await notes.list_for_user(session, actors["pm"])).items[0]
    assert first.document_id == doc.id and first.params["doc_label_key"] == "contract.doc.claim"

    await docs.approve(session, actors["pm"], doc)  # step 2 opens -> gm-role holders
    assert await _kinds(session, actors["gm"]) == [pending]
    assert await _kinds(session, actors["both"]) == [pending, pending]
    await docs.approve(session, actors["gm"], doc)
    assert await _kinds(session, actors["editor"]) == [("document.approved", doc.number)]

    other = await submitted(session, actors, "50.00")
    await docs.return_to_draft(session, actors["pm"], other, "fatura eksik")
    page = await notes.list_for_user(session, actors["editor"])
    assert page.items[0].kind == "document.returned"
    assert page.items[0].params["note"] == "fatura eksik"


class Recorder:
    name = "email"

    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    async def deliver(self, session: AsyncSession, user: User, notification: Notification) -> None:
        self.sent.append((user.email, notification.kind))


async def test_preferences_and_channels(session: AsyncSession, actors: dict[str, Any]) -> None:
    editor = actors["editor"]
    recorder = Recorder()
    notes.register_channel(recorder)
    try:
        prefs = await notes.preferences(session, editor)
        assert prefs["document.approved"] == {"in_app": True, "email": True}
        await notes.set_preference(session, editor, "document.approved", "in_app", False)
        with pytest.raises(ValueError):
            await notes.set_preference(session, editor, "document.approved", "sms", False)
        doc = await submitted(session, actors, "10.00")
        await docs.approve(session, actors["pm"], doc)
        assert await _kinds(session, editor) == []  # in-app switched off
        assert ("editor@example.com", "document.approved") in recorder.sent
        await notes.set_preference(session, editor, "document.approved", "email", False)
        recorder.sent.clear()
        await docs.approve(session, actors["pm"], await submitted(session, actors, "20.00"))
        assert recorder.sent == [("both@example.com", "approval.pending"),
                                 ("pm@example.com", "approval.pending")]  # fmt: skip
    finally:
        notes.unregister_channel("email")
    with pytest.raises(ValueError):
        await notes.notify(session, editor.org_id, [editor.user_id], "unknown.kind")


@pytest.fixture
async def http(session: AsyncSession) -> AsyncIterator[AsyncClient]:
    app = create_app(store=MemoryStore())

    async def override() -> AsyncIterator[AsyncSession]:
        yield session
        await session.flush()

    app.dependency_overrides[get_session] = override
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as c:
        yield c


async def test_api_cursor_and_read(
    session: AsyncSession, actors: dict[str, Any], http: AsyncClient
) -> None:
    for gross in ("1.00", "2.00", "3.00"):
        await submitted(session, actors, gross)
    before = utcnow() - timedelta(seconds=1)
    login = {"email": "pm@example.com", "password": "uzun-ve-guclu-parola"}
    assert (await http.post("/api/v1/auth/login", json=login)).status_code == 200

    first = (await http.get("/api/v1/notifications", params={"limit": 2})).json()
    assert len(first["items"]) == 2 and first["unread"] == 3 and first["next_cursor"]
    assert first["items"][0]["message_key"] == "notification.approval.pending"
    rest = (await http.get("/api/v1/notifications", params={"cursor": first["next_cursor"]})).json()
    ids = [i["id"] for i in first["items"] + rest["items"]]
    assert len(rest["items"]) == 1 and rest["next_cursor"] is None and len(set(ids)) == 3
    bad = await http.get("/api/v1/notifications", params={"cursor": "%%%"})
    assert bad.status_code == 422

    marked = await http.post("/api/v1/notifications/read", json={"ids": ids[:1]})
    assert marked.json() == {"marked": 1}
    assert (await http.get("/api/v1/notifications/unread-count")).json() == {"unread": 2}
    unread = (await http.get("/api/v1/notifications", params={"unread_only": True})).json()
    assert len(unread["items"]) == 2
    assert (await http.post("/api/v1/notifications/read", json={})).json() == {"marked": 2}

    changed = (
        await http.get("/api/v1/notifications", params={"updated_after": before.isoformat()})
    ).json()
    assert len(changed["items"]) == 3 and all(i["read"] for i in changed["items"])
    off = {"kind": "approval.pending", "enabled": False}
    prefs = (await http.put("/api/v1/notifications/preferences", json=off)).json()
    assert prefs["approval.pending"]["in_app"] is False

    # notifications of others are invisible
    others = await session.scalars(
        select(Notification.id).where(Notification.user_id != actors["pm"].user_id)
    )
    other_id = next(iter(others), uuid.uuid4())
    assert (
        await http.post("/api/v1/notifications/read", json={"ids": [str(other_id)]})
    ).json() == {"marked": 0}

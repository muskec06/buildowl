"""Push channel (D-140): device tokens, short texts without notes, sent after commit only,
invalid tokens pruned, the device endpoints."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import notifications, push
from buildowl.core.context import ServiceContext
from buildowl.core.models import Notification, Org, PushDevice, User
from buildowl.core.modules import load_modules
from buildowl.core.seed import seed
from buildowl.core.users import create_user
from tests.db.fixtures import login

pytestmark = pytest.mark.db
PASSWORD = "uzun-ve-guclu-parola"


@pytest.fixture
def fake() -> Iterator[push.FakePushSender]:
    sender = push.FakePushSender()
    assert push.install(sender)
    yield sender
    notifications.unregister_channel(push.PUSH)


@pytest.fixture
async def users(session: AsyncSession) -> tuple[Org, User, User]:
    load_modules()
    org = (await seed(session)).org
    tr = await create_user(session, org.id, email="ayse@ornek.test", display_name="Örnek Ayşe",
                           password=PASSWORD)  # fmt: skip
    en = await create_user(session, org.id, email="ali@ornek.test", display_name="Örnek Ali",
                           password=PASSWORD)  # fmt: skip
    en.locale = "en"
    await session.flush()
    return org, tr, en


def test_compose_is_short_and_leaves_the_note_out() -> None:
    params = {"number": "HKD-2026-0001", "note": "Örnek gizli açıklama"}
    note = Notification(kind=notifications.DOCUMENT_RETURNED, params=params)
    device = PushDevice(token="tok-123456", platform="android")
    msg = push.compose(device, User(email="a@ornek.test", display_name="A", locale="tr"), note)
    assert msg.body == "HKD-2026-0001 düzeltme için geri gönderildi"
    assert "gizli" not in msg.body and msg.data["path"] == "/approvals"
    ops = Notification(kind=notifications.OPS_ALERT, params={"count": 2, "codes": "disk"})
    en = push.compose(device, User(email="b@ornek.test", display_name="B", locale="en"), ops)
    assert (en.body, en.data["path"]) == ("System alert: 2 problem(s)", "/system")


async def test_register_moves_a_token_and_validates(
    session: AsyncSession, users: tuple[Org, User, User]
) -> None:
    org, tr, en = users
    a, b = ServiceContext(org.id, tr.id), ServiceContext(org.id, en.id)
    await push.register_device(session, a, "android", "tok-shared")
    await push.register_device(session, b, "android", "tok-shared")  # same phone, new login
    devices = (await session.scalars(select(PushDevice))).all()
    assert [(d.user_id, d.token) for d in devices] == [(en.id, "tok-shared")]
    with pytest.raises(ValueError):
        await push.register_device(session, a, "windows", "tok-x")
    assert not await push.remove_device(session, a, "tok-shared")  # not a's token
    assert await push.remove_device(session, b, "tok-shared")


async def test_push_after_commit_honours_opt_out_and_prunes(
    session: AsyncSession, fake: push.FakePushSender, users: tuple[Org, User, User]
) -> None:
    org, tr, en = users
    for user, token in ((tr, "tok-ayse-1"), (tr, "invalid-ayse-2"), (en, "tok-ali-1")):
        await push.register_device(session, ServiceContext(org.id, user.id), "android", token)
    ctx = ServiceContext(org_id=org.id, user_id=en.id)
    assert (await notifications.preferences(session, ctx))[notifications.OPS_ALERT] == {
        "in_app": True, "push": True}  # fmt: skip
    await notifications.set_preference(session, ctx, notifications.OPS_ALERT, push.PUSH, False)
    params = {"count": 1, "codes": "backup_stale"}

    with pytest.raises(RuntimeError):
        async with session.begin_nested():  # rolled back: nothing goes out
            await notifications.notify(session, org.id, [tr.id], notifications.OPS_ALERT,
                                       params=params)  # fmt: skip
            raise RuntimeError
    await notifications.notify(session, org.id, [tr.id, en.id], notifications.OPS_ALERT,
                               params=params)  # fmt: skip
    await session.commit()
    push.wait()
    assert sorted(m.token for m in fake.sent) == ["invalid-ayse-2", "tok-ayse-1"]
    assert fake.sent[0].body == "Sistem uyarısı: 1 sorun"

    await notifications.notify(session, org.id, [tr.id], notifications.OPS_ALERT, params=params)
    tokens = set(await session.scalars(select(PushDevice.token)))
    assert tokens == {"tok-ayse-1", "tok-ali-1"}  # the invalid one was pruned on the next run


def test_install_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("BUILDOWL_PUSH_PROVIDER", raising=False)
    assert push.install() is False and push.PUSH not in notifications.channel_names()
    monkeypatch.setenv("BUILDOWL_PUSH_PROVIDER", "fake")
    assert push.install() is True and push.PUSH in notifications.channel_names()
    monkeypatch.setenv("BUILDOWL_PUSH_PROVIDER", "fcm")
    with pytest.raises(ValueError):
        push.install()
    notifications.unregister_channel(push.PUSH)


async def test_device_endpoints(
    api: AsyncClient, session: AsyncSession, users: tuple[Org, User, User]
) -> None:
    await login(api, "ayse@ornek.test")
    body = {"platform": "ios", "token": "apns-token-0001"}
    off = await api.post("/api/v1/notifications/devices", json=body)
    assert (off.status_code, off.json()["detail"]["code"]) == (409, "push_off")
    assert push.install(push.FakePushSender())
    try:
        ok = await api.post("/api/v1/notifications/devices", json=body)
        assert ok.json() == {"platform": "ios", "registered": True}
        bad = await api.post("/api/v1/notifications/devices", json={**body, "platform": "x"})
        assert bad.status_code == 422
        gone = await api.post("/api/v1/notifications/devices/remove", json={"token": body["token"]})
        assert gone.json() == {"removed": True}
    finally:
        notifications.unregister_channel(push.PUSH)

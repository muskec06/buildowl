from __future__ import annotations

from collections.abc import Iterator

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import mail, notifications
from buildowl.core.context import ServiceContext
from buildowl.core.models import Notification, Org, User
from buildowl.core.modules import load_modules
from buildowl.core.seed import seed
from buildowl.core.users import create_user
from tests.fake_smtp import FakeSmtp

pytestmark = pytest.mark.db
PASSWORD = "uzun-ve-guclu-parola"
SMTP_VARS = ("HOST", "PORT", "USER", "PASSWORD", "FROM", "TLS")


@pytest.fixture
def smtp() -> Iterator[FakeSmtp]:
    with FakeSmtp() as server:
        yield server
    notifications.unregister_channel(mail.EMAIL)


def settings(server: FakeSmtp, **kw: str) -> mail.SmtpSettings:
    return mail.SmtpSettings(
        host="127.0.0.1", port=server.port, sender="bildirim@ornek.test", tls="none", **kw
    )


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


def test_settings_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in SMTP_VARS:
        monkeypatch.delenv(f"BUILDOWL_SMTP_{name}", raising=False)
    assert mail.SmtpSettings.from_env() is None
    monkeypatch.setenv("BUILDOWL_SMTP_HOST", "smtp.ornek.test")
    assert mail.SmtpSettings.from_env() is None  # no sender
    monkeypatch.setenv("BUILDOWL_SMTP_FROM", "bildirim@ornek.test")
    monkeypatch.setenv("BUILDOWL_SMTP_PASSWORD", "gizli-deger")
    s = mail.SmtpSettings.from_env()
    assert s is not None and (s.port, s.tls) == (587, "starttls")
    assert "gizli" not in repr(s)
    monkeypatch.setenv("BUILDOWL_SMTP_TLS", "ssl")
    assert mail.SmtpSettings.from_env().port == 465  # type: ignore[union-attr]
    monkeypatch.setenv("BUILDOWL_SMTP_TLS", "maybe")
    with pytest.raises(ValueError):
        mail.SmtpSettings.from_env()


def test_compose_follows_user_locale(smtp: FakeSmtp, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BUILDOWL_PUBLIC_URL", "https://buildowl.ornek.test")
    note = Notification(kind=notifications.OPS_ALERT, params={"count": 2, "codes": "disk_low"})
    tr = User(email="ayse@ornek.test", display_name="Örnek Ayşe", locale=None)
    en = User(email="ali@ornek.test", display_name="Örnek Ali", locale="en")
    msg = mail.compose(settings(smtp), tr, note)
    assert msg["Subject"] == "BuildOwl: Sistem uyarısı: 2 sorun bulundu (disk_low)"
    assert "https://buildowl.ornek.test" in msg.get_content()
    assert "ayse@ornek.test" in msg["To"]
    assert "Open the app" in mail.compose(settings(smtp), en, note).get_content()


def test_send_skips_refused_address_and_survives_dead_server(smtp: FakeSmtp) -> None:
    note = Notification(kind=notifications.OPS_ALERT, params={"count": 1, "codes": "x"})
    good = mail.compose(settings(smtp), User(email="a@ornek.test", display_name="A"), note)
    bad = mail.compose(settings(smtp), User(email="yok@ornek.test", display_name="B"), note)
    smtp.reject.add("yok@ornek.test")
    assert mail.send(settings(smtp, user="u", password="p"), [bad, good]) == 1
    assert [r for r, _ in smtp.messages] == [["a@ornek.test"]]
    assert smtp.logins  # authenticated
    dead = mail.SmtpSettings(host="127.0.0.1", port=1, sender="b@ornek.test", tls="none")
    assert mail.send(dead, [good]) == 0


async def test_mail_goes_after_commit_only_and_honours_opt_out(
    session: AsyncSession, smtp: FakeSmtp, users: tuple[Org, User, User]
) -> None:
    org, tr, en = users
    assert mail.install(settings(smtp))
    ctx = ServiceContext(org_id=org.id, user_id=en.id)
    prefs = await notifications.preferences(session, ctx)
    assert prefs[notifications.OPS_ALERT] == {"in_app": True, "email": True}
    await notifications.set_preference(session, ctx, notifications.OPS_ALERT, mail.EMAIL, False)
    params = {"count": 1, "codes": "backup_stale"}

    with pytest.raises(RuntimeError):
        async with session.begin_nested():  # rolled back: its mail is dropped
            await notifications.notify(session, org.id, [tr.id], notifications.OPS_ALERT,
                                       params=params)  # fmt: skip
            raise RuntimeError
    mail.wait()
    assert smtp.messages == []

    await notifications.notify(session, org.id, [tr.id, en.id], notifications.OPS_ALERT,
                               params=params)  # fmt: skip
    await session.commit()
    mail.wait()
    assert [r for r, _ in smtp.messages] == [["ayse@ornek.test"]]  # en opted out of e-mail
    assert "Sistem uyarısı" in smtp.messages[0][1]["Subject"]


def test_install_without_settings_removes_channel(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in SMTP_VARS:
        monkeypatch.delenv(f"BUILDOWL_SMTP_{name}", raising=False)
    assert mail.install() is False
    assert notifications.channel_names() == ("in_app",)

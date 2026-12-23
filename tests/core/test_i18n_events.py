from __future__ import annotations

import uuid
from typing import Any

from buildowl.core import audit_log
from buildowl.core.events import Event, EventBus
from buildowl.core.i18n import LOCALES, catalog, translate
from buildowl.core.modules import load_modules
from buildowl.core.notifications import KINDS


def test_catalogs_have_same_keys_and_cover_kinds() -> None:
    keys = [set(catalog(loc)) for loc in LOCALES]
    assert all(k == keys[0] for k in keys)
    assert {f"notification.{k}" for k in KINDS} <= keys[0]


def test_translate() -> None:
    key = "notification.approval.pending"
    assert translate(key, number="HKD-2026-0001") == "HKD-2026-0001 onayınızı bekliyor"
    assert translate(key, "en", number="X") == "X is waiting for your approval"
    assert translate(key, "de") == "{number} onayınızı bekliyor"  # unknown locale -> TR
    assert translate("yok.anahtar") == "yok.anahtar"


async def test_wildcard_subscription() -> None:
    bus, seen = EventBus(), []

    async def handler(event: Event, _s: Any) -> None:
        seen.append(event.name)

    bus.subscribe("*.submitted", handler)
    for name in ("contract.claim.submitted", "contract.claim.approved", "submitted"):
        await bus.publish(Event(name, uuid.uuid4()), None)  # pyright: ignore[reportArgumentType]
    assert seen == ["contract.claim.submitted"]


def test_every_logged_record_type_has_a_name() -> None:
    load_modules()
    missing = [e for e in audit_log.entities() if f"audit.entity.{e}" not in catalog("tr")]
    assert not missing

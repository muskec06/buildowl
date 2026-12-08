"""Module bootstrap and per-org enable/disable."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.events import EventBus, bus
from buildowl.core.models import OrgModule
from buildowl.core.registry import ManifestError, Registry, registry

_loaded: set[int] = set()


def load_modules(
    reg: Registry = registry, event_bus: EventBus = bus, package: str = "buildowl.modules"
) -> Registry:
    """Discover manifests, import module models and wire event handlers (once per registry)."""
    if id(reg) in _loaded:
        return reg
    reg.discover(package)
    reg.import_models()
    event_bus.wire(reg.modules.values())
    _loaded.add(id(reg))
    return reg


async def enabled_modules(
    session: AsyncSession, org_id: uuid.UUID, reg: Registry = registry
) -> set[str]:
    rows = await session.scalars(
        select(OrgModule.module).where(OrgModule.org_id == org_id, OrgModule.enabled.is_(True))
    )
    return {name for name in rows if name in reg.modules}


async def set_module_enabled(
    session: AsyncSession,
    org_id: uuid.UUID,
    name: str,
    enabled: bool,
    reg: Registry = registry,
) -> None:
    if name not in reg.modules:
        raise ManifestError(f"unknown module {name!r}")
    row = await session.get(OrgModule, (org_id, name))
    if row is None:
        session.add(OrgModule(org_id=org_id, module=name, enabled=enabled))
    else:
        row.enabled = enabled
    await session.flush()

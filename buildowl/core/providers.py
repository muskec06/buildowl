"""Cross-module reads without imports (D-103).

A module that needs data owned by another module asks for it by name; every enabled module
that lists the name in its manifest `provides` answers. Handlers run with the caller's
context: they keep to `ctx.org_id` and leave the permission check to the caller, which
already checked its own read permission. Answers are calc types or plain values, never ORM
rows, so the consumer does not depend on the provider's tables.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import ServiceContext
from buildowl.core.modules import enabled_modules
from buildowl.core.registry import Registry, registry, resolve


async def gather(
    session: AsyncSession, ctx: ServiceContext, name: str, reg: Registry = registry,
    **kwargs: Any,
) -> list[Any]:  # fmt: skip
    """Answers of every enabled provider of `name`, in module order; [] when none."""
    enabled = await enabled_modules(session, ctx.org_id)
    return [await resolve(p.handler)(session, ctx, **kwargs) for p in reg.providers(name, enabled)]

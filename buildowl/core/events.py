"""In-process event bus. Handlers run in the publisher's transaction (same session), in
subscription order, so a failing handler rolls back the whole write.

Event names are `<noun>.<verb>` constants declared by the publishing module (its events.py)
and listed in its manifest `publishes`; subscribers are wired from manifests.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Awaitable, Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.db import utcnow
from buildowl.core.registry import Manifest, resolve


@dataclass(frozen=True, slots=True)
class Event:
    name: str
    org_id: uuid.UUID
    payload: Mapping[str, Any] = field(default_factory=dict[str, Any])
    project_id: uuid.UUID | None = None
    actor_id: uuid.UUID | None = None
    occurred_at: datetime = field(default_factory=utcnow)


type Handler = Callable[[Event, AsyncSession], Awaitable[None]]


class EventBus:
    def __init__(self) -> None:
        # event name -> [(owning module or None for core, handler)]
        self._handlers: defaultdict[str, list[tuple[str | None, Handler]]] = defaultdict(list)

    def subscribe(self, name: str, handler: Handler, module: str | None = None) -> None:
        entry = (module, handler)
        if entry not in self._handlers[name]:
            self._handlers[name].append(entry)

    def on(self, name: str, module: str | None = None) -> Callable[[Handler], Handler]:
        def decorator(handler: Handler) -> Handler:
            self.subscribe(name, handler, module)
            return handler

        return decorator

    def wire(self, manifests: Iterable[Manifest]) -> None:
        """Subscribe every manifest's handlers, tagged with the module name."""
        for m in manifests:
            for s in m.subscriptions:
                self.subscribe(s.event, resolve(s.handler), m.name)

    def handlers(self, name: str, enabled: Iterable[str] | None = None) -> list[Handler]:
        """Handlers for an event; module handlers only if the module is enabled (None = all).

        A subscription to `*.<suffix>` receives every event ending in `.<suffix>` (core use:
        e.g. `*.submitted` for all document types)."""
        allowed = None if enabled is None else set(enabled)
        entries = list(self._handlers.get(name, ()))
        if "." in name:
            entries += self._handlers.get("*." + name.rsplit(".", 1)[1], ())
        return [
            h for module, h in entries if module is None or allowed is None or module in allowed
        ]

    def clear(self) -> None:
        self._handlers.clear()

    async def publish(
        self, event: Event, session: AsyncSession, enabled: Iterable[str] | None = None
    ) -> None:
        for handler in self.handlers(event.name, enabled):
            await handler(event, session)


bus = EventBus()

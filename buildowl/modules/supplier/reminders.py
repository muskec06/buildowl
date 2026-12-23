"""Provider `core.due`: firm documents (insurance, certificates) running out."""

from __future__ import annotations

import uuid
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import ServiceContext
from buildowl.core.models import Party
from buildowl.core.reminders import Due, lead_days
from buildowl.modules.supplier.models import SupplierDocument
from buildowl.modules.supplier.service import EXPIRING_DAYS, WRITE

DAYS = "supplier.reminder_days"


async def due(session: AsyncSession, ctx: ServiceContext, *, today: date) -> list[Due]:
    """The latest document of each kind and firm: a renewed one replaces the old. Documents of
    the kind "other" are not versions of each other."""
    until = today + timedelta(days=await lead_days(session, ctx.org_id, DAYS, EXPIRING_DAYS))
    rows = await session.execute(
        select(SupplierDocument, Party.name)
        .join(Party, Party.id == SupplierDocument.party_id)
        .where(SupplierDocument.org_id == ctx.org_id)
    )
    latest: dict[tuple[uuid.UUID, str], tuple[SupplierDocument, date, str]] = {}
    for doc, firm in rows:
        key = (doc.party_id, doc.kind if doc.kind != "other" else str(doc.id))
        ends = doc.valid_until or date.max
        if key not in latest or ends > latest[key][1]:
            latest[key] = (doc, ends, firm)
    return [
        Due(code="supplier.document", entity_id=doc.id, label=firm, on=ends, permission=WRITE,
            path=f"/supplier/{doc.party_id}", list_path="/supplier")
        for doc, ends, firm in latest.values() if ends <= until
    ]  # fmt: skip

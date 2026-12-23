"""Provider `core.due`: contracts running out of time."""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from buildowl.core import documents
from buildowl.core.context import ServiceContext
from buildowl.core.models import Document
from buildowl.core.reminders import Due, lead_days
from buildowl.modules.contract.models import Contract, FinalAccount
from buildowl.modules.contract.service import CONTRACT_DOC, FINAL_DOC

DAYS = "contract.reminder_days"


async def due(session: AsyncSession, ctx: ServiceContext, *, today: date) -> list[Due]:
    """Approved contracts without an approved final account."""
    until = today + timedelta(days=await lead_days(session, ctx.org_id, DAYS, 30))
    final_doc = aliased(Document)
    closed = (
        select(FinalAccount.id)
        .join(final_doc, (final_doc.entity_id == FinalAccount.id)
              & (final_doc.doc_type == FINAL_DOC))
        .where(FinalAccount.contract_id == Contract.id,
               final_doc.status == documents.Status.APPROVED)
        .exists()
    )  # fmt: skip
    rows = await session.scalars(
        select(Contract)
        .join(Document, (Document.entity_id == Contract.id) & (Document.doc_type == CONTRACT_DOC))
        .where(Contract.org_id == ctx.org_id, Document.status == documents.Status.APPROVED,
               Contract.end_date <= until, ~closed)
    )  # fmt: skip
    return [
        Due(code="contract.end", entity_id=c.id, label=c.number, on=c.end_date,
            permission="contract.write", path=f"/contract/{c.id}", list_path="/contract",
            project_id=c.project_id)
        for c in rows if c.end_date is not None
    ]  # fmt: skip

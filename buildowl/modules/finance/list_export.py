"""Payment and cheque lists as Excel, as the web list shows them (core/list_export.py)."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import unallocated
from buildowl.core.context import ServiceContext
from buildowl.core.i18n import translate
from buildowl.core.list_export import FETCH, Spec, limited, list_xlsx, names
from buildowl.core.models import Party
from buildowl.core.orgtime import local_today
from buildowl.core.permissions import AMOUNTS_READ
from buildowl.core.xlsx import Row
from buildowl.modules.finance import cheques, service
from buildowl.modules.finance.schemas import ChequeFilter, PaymentFilter

PAYMENT_COLUMNS: Spec = {
    "payment_date": ("payment.field.payment_date", "date"),
    "party": ("payment.field.party", "text"),
    "method": ("payment.field.method", "text"),
    "reference": ("payment.field.reference", "text"),
    "number_series": ("list.document_no", "text"),
    "amount": ("payment.field.amount", "money"),
    "unallocated": ("payment.field.unallocated", "money"),
    "status": ("list.status", "text"),
}
CHEQUE_COLUMNS: Spec = {
    "due_date": ("cheque.field.due_date", "date"),
    "direction": ("cheque.field.direction", "text"),
    "cheque_no": ("cheque.field.cheque_no", "text"),
    "bank": ("cheque.field.bank", "text"),
    "party": ("cheque.field.party", "text"),
    "amount": ("cheque.field.amount", "money"),
    "status": ("cheque.field.status", "text"),
}


async def payments_xlsx(
    session: AsyncSession, ctx: ServiceContext, filters: PaymentFilter,
    *, columns: Sequence[str] | None = None,
) -> bytes:  # fmt: skip
    lang = filters.lang
    found = limited(await service.list_payments(session, ctx, filters, limit=FETCH))
    parties = await names(session, Party, {p.party_id for p, _, _, _ in found})
    rows: list[Row] = [
        {
            "payment_date": p.payment_date,
            "party": parties.get(p.party_id, ""),
            "method": translate(f"payment.method.{p.method}", lang),
            "reference": p.reference,
            "number_series": d.number,
            "amount": p.amount,
            "unallocated": unallocated(p.amount, [allocated]),
            "status": translate(f"status.{d.status}", lang),
        }
        for p, d, _, allocated in found
    ]
    return await list_xlsx(
        "payment.list.title", PAYMENT_COLUMNS, rows, columns=columns, lang=lang,
        amounts=ctx.can(AMOUNTS_READ, filters.project_id),
    )  # fmt: skip


async def cheques_xlsx(
    session: AsyncSession, ctx: ServiceContext, filters: ChequeFilter,
    *, columns: Sequence[str] | None = None,
) -> bytes:  # fmt: skip
    lang = filters.lang
    today = await local_today(session, ctx.org_id)
    found = limited(await cheques.list_cheques(session, ctx, filters, today, limit=FETCH))
    parties = await names(session, Party, {c.party_id for c in found})
    rows: list[Row] = [
        {
            "due_date": c.due_date,
            "direction": translate(f"cheque.direction.{c.direction}", lang),
            "cheque_no": c.cheque_no,
            "bank": c.bank,
            "party": parties.get(c.party_id, ""),
            "amount": c.amount,
            "status": translate(f"cheque.status.{c.status}", lang),
        }
        for c in found
    ]
    return await list_xlsx(
        "cheque.list.title", CHEQUE_COLUMNS, rows, columns=columns, lang=lang,
        amounts=ctx.can(AMOUNTS_READ, filters.project_id),
    )  # fmt: skip

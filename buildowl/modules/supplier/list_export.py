"""Company cards as Excel, as the web list shows them (core/list_export.py)."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import ServiceContext
from buildowl.core.i18n import translate
from buildowl.core.list_export import Spec, list_xlsx
from buildowl.core.xlsx import Row
from buildowl.modules.supplier import service
from buildowl.modules.supplier.schemas import SupplierListFilter

COLUMNS: Spec = {
    "name": ("supplier.field.name", "text"),
    "roles": ("supplier.field.roles", "text"),
    "categories": ("supplier.field.categories", "text"),
    "tax_no": ("supplier.field.tax_no", "text"),
    "phone": ("supplier.field.phone", "text"),
    "documents": ("supplier.field.documents", "text"),
}


def _role(role: str, lang: str) -> str:
    key = f"party.role.{role}"
    text = translate(key, lang)
    return role if text == key else text


async def suppliers_xlsx(
    session: AsyncSession, ctx: ServiceContext, filters: SupplierListFilter,
    *, columns: Sequence[str] | None = None,
) -> bytes:  # fmt: skip
    lang = filters.lang

    def documents(expired: int, expiring: int) -> str | None:
        parts = [(expired, "expired"), (expiring, "expiring")]
        return ", ".join(
            translate(f"supplier.docs.{state}", lang, count=n) for n, state in parts if n
        ) or None  # fmt: skip

    # The typed text looks in every column, as on screen, not only in the name and tax number.
    found = await service.list_suppliers(session, ctx, filters.model_copy(update={"q": None}))
    rows: list[Row] = [
        {
            "name": r.name,
            "roles": ", ".join(_role(x, lang) for x in r.roles),
            "categories": ", ".join(r.categories),
            "tax_no": r.tax_no,
            "phone": r.phone,
            "documents": documents(r.expired_documents, r.expiring_documents),
        }
        for r in found
    ]
    return await list_xlsx(
        "supplier.list.title", COLUMNS, rows, columns=columns, amounts=True, lang=lang,
        view=filters,
    )  # fmt: skip

"""Find a record by its number or name from anywhere (Ctrl+K in the web app).

Core looks through the document numbers; a module adds its own records with a
`Provider(SEARCH, handler)` in its manifest: `handler(session, ctx, needle=...) -> list[Hit]`,
at most `LIMIT` of them and only what the caller may read. Hits carry no amounts. Matching
ignores case and Turkish letters ("insaat" finds "İnşaat")."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, replace
from typing import Any

from sqlalchemy import ColumnElement, and_, func, or_, select, true
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import documents
from buildowl.core.context import ServiceContext
from buildowl.core.models import Document, Project
from buildowl.core.modules import enabled_modules
from buildowl.core.providers import gather
from buildowl.core.registry import Registry, registry

SEARCH = "core.search"  # provider name
LIMIT = 8  # per kind
MIN_LENGTH = 2
_FROM, _TO = "İIıŞşĞğÜüÖöÇçÂâÎîÛû", "iiissgguuooccaaiiuu"
_TABLE = str.maketrans(_FROM, _TO)


@dataclass(frozen=True, slots=True)
class Hit:
    kind: str  # i18n key of what it is
    title: str
    detail: str
    path: str  # the record in the web app
    project_id: uuid.UUID | None = None


def fold(text: str) -> str:
    return text.translate(_TABLE).lower().strip()


def matches(column: Any, needle: str) -> ColumnElement[bool]:
    """`needle` must come from `fold`."""
    folded = func.lower(func.translate(column, _FROM, _TO))
    return folded.contains(needle, autoescape=True)


def readable(ctx: ServiceContext, permission: str, project_id: Any) -> ColumnElement[bool]:
    """Rows of the projects where the caller holds `permission`."""
    if ctx.can(permission):
        return true()
    allowed = [p for p, perms in ctx.project_permissions.items() if permission in perms]
    return project_id.in_(allowed)


async def _documents(
    session: AsyncSession, ctx: ServiceContext, needle: str, reg: Registry
) -> list[Hit]:
    types = {t.code: t for t in reg.document_types(await enabled_modules(session, ctx.org_id, reg))}
    if not types:
        return []
    allowed = [
        and_(Document.doc_type == t.code,
             or_(*(readable(ctx, p, Document.project_id)
                   for p in (f"{t.code.split('.', 1)[0]}.read", t.write, t.approve))))
        for t in types.values()
    ]  # fmt: skip
    rows = list(await session.scalars(
        select(Document)
        .where(Document.org_id == ctx.org_id, matches(Document.number, needle), or_(*allowed))
        .order_by(func.length(Document.number), Document.submitted_at.desc(), Document.id)
        .limit(LIMIT)
    ))  # fmt: skip
    about = await documents.describe(session, ctx, rows, reg)
    hits: list[Hit] = []
    for doc in rows:
        summary = about.get(doc.id)
        detail = [summary.party, summary.subject] if summary else []
        kind = types[doc.doc_type]
        hits.append(Hit(
            kind=kind.label_key, title=doc.number or "",
            detail=" · ".join(x for x in detail if x),
            path=kind.web_path.replace("{entity_id}", str(doc.entity_id)),
            project_id=doc.project_id,
        ))  # fmt: skip
    return hits


async def search(
    session: AsyncSession, ctx: ServiceContext, text: str, reg: Registry = registry
) -> list[Hit]:
    """Documents by number first, then what the modules find; one line per record."""
    needle = fold(text)
    if len(needle) < MIN_LENGTH:
        return []
    found = await _documents(session, ctx, needle, reg)
    for answer in await gather(session, ctx, SEARCH, reg, needle=needle):
        found += answer
    unique: dict[str, Hit] = {}
    for hit in found:
        unique.setdefault(hit.path, hit)
    ids = {h.project_id for h in unique.values()} - {None}
    if len(ids) > 1:  # say which project only when it differs
        rows = await session.execute(select(Project.id, Project.code).where(Project.id.in_(ids)))
        codes: dict[uuid.UUID | None, str] = {i: code for i, code in rows.all()}
        return [
            replace(h, detail=" · ".join(x for x in (h.detail, codes.get(h.project_id)) if x))
            for h in unique.values()
        ]
    return list(unique.values())

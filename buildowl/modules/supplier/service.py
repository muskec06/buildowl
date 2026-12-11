"""supplier service: the only interface other code uses. Permission checks happen here.

A supplier is a core company card (`core_party`) seen with this module's profile, contacts and
tracked documents; the card itself is written through core (`buildowl.core.parties`)."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date, timedelta
from typing import cast

from sqlalchemy import any_, func, literal, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core import files
from buildowl.core.context import Conflict, NotFound, ServiceContext, check_org, require
from buildowl.core.models import Party
from buildowl.core.orgtime import local_today
from buildowl.modules.supplier.models import SupplierContact, SupplierDocument, SupplierProfile
from buildowl.modules.supplier.schemas import (
    ContactIn,
    ContactOut,
    DocumentKind,
    ProfileIn,
    ProfileOut,
    SupplierDetail,
    SupplierDocumentIn,
    SupplierDocumentOut,
    SupplierFilter,
    SupplierRow,
    Validity,
)

READ, WRITE = "supplier.read", "supplier.write"
DOCUMENT_FILES = "supplier.document"  # attachable kind (manifest)
EXPIRING_DAYS = 30  # a document running out within this many days is "expiring"
MAX_ROWS = 2000


def validity(valid_until: date | None, today: date) -> Validity:
    """open: no end date; expired: ended before today; expiring: ends within EXPIRING_DAYS."""
    if valid_until is None:
        return "open"
    if valid_until < today:
        return "expired"
    if valid_until <= today + timedelta(days=EXPIRING_DAYS):
        return "expiring"
    return "valid"


async def _party(session: AsyncSession, ctx: ServiceContext, party_id: uuid.UUID) -> Party:
    party = await session.get(Party, party_id)
    if party is None:
        raise NotFound("party not found")
    check_org(ctx, party.org_id)
    return party


def _profile_out(p: SupplierProfile | None) -> ProfileOut:
    if p is None:
        return ProfileOut(tax_office=None, iban=None, payment_terms=None, categories=[])
    return ProfileOut(
        tax_office=p.tax_office, iban=p.iban, payment_terms=p.payment_terms,
        categories=list(p.categories),
    )  # fmt: skip


def _contact_out(c: SupplierContact) -> ContactOut:
    return ContactOut(id=c.id, name=c.name, title=c.title, phone=c.phone, email=c.email,
                      note=c.note)  # fmt: skip


def _document_out(d: SupplierDocument, today: date) -> SupplierDocumentOut:
    return SupplierDocumentOut(
        id=d.id, kind=cast(DocumentKind, d.kind), reference=d.reference, issued_on=d.issued_on,
        valid_until=d.valid_until, note=d.note, validity=validity(d.valid_until, today),
    )  # fmt: skip


async def list_suppliers(
    session: AsyncSession, ctx: ServiceContext, filters: SupplierFilter
) -> list[SupplierRow]:
    """Company cards with categories and document warnings, by name."""
    require(ctx, READ)
    today = await local_today(session, ctx.org_id)
    query = (
        select(Party, SupplierProfile)
        .outerjoin(SupplierProfile, SupplierProfile.party_id == Party.id)
        .where(Party.org_id == ctx.org_id)
        .order_by(func.lower(Party.name))
        .limit(MAX_ROWS)
    )
    if filters.role:
        query = query.where(literal(filters.role) == any_(Party.roles))
    if filters.q:
        like = f"%{filters.q.strip().lower()}%"
        query = query.where(
            func.lower(Party.name).like(like)
            | func.lower(func.coalesce(Party.tax_no, "")).like(like)
        )
    rows = (await session.execute(query)).all()
    ids = [p.id for p, _ in rows]
    expired: defaultdict[uuid.UUID, int] = defaultdict(int)
    expiring: defaultdict[uuid.UUID, int] = defaultdict(int)
    if ids:
        docs = await session.execute(
            select(SupplierDocument.party_id, SupplierDocument.valid_until).where(
                SupplierDocument.org_id == ctx.org_id, SupplierDocument.party_id.in_(ids),
                SupplierDocument.valid_until.is_not(None),
            )
        )  # fmt: skip
        for party_id, until in docs:
            state = validity(until, today)
            if state == "expired":
                expired[party_id] += 1
            elif state == "expiring":
                expiring[party_id] += 1
    out = [
        SupplierRow(
            party_id=p.id, name=p.name, roles=list(p.roles), tax_no=p.tax_no, phone=p.phone,
            categories=list(prof.categories) if prof else [],
            expired_documents=expired[p.id], expiring_documents=expiring[p.id],
            changed_at=max(p.updated_at, prof.updated_at) if prof else p.updated_at,
        )
        for p, prof in rows
    ]  # fmt: skip
    if filters.category:
        wanted = filters.category.strip().casefold()
        out = [r for r in out if any(c.casefold() == wanted for c in r.categories)]
    if filters.documents == "expired":
        out = [r for r in out if r.expired_documents]
    elif filters.documents == "expiring":
        out = [r for r in out if r.expiring_documents]
    return out


async def get_supplier(
    session: AsyncSession, ctx: ServiceContext, party_id: uuid.UUID
) -> SupplierDetail:
    require(ctx, READ)
    party = await _party(session, ctx, party_id)
    today = await local_today(session, ctx.org_id)
    profile = await session.scalar(
        select(SupplierProfile).where(SupplierProfile.party_id == party.id)
    )
    contacts = await session.scalars(
        select(SupplierContact)
        .where(SupplierContact.party_id == party.id)
        .order_by(func.lower(SupplierContact.name), SupplierContact.id)
    )
    documents = await session.scalars(
        select(SupplierDocument)
        .where(SupplierDocument.party_id == party.id)
        .order_by(SupplierDocument.valid_until.asc().nulls_last(), SupplierDocument.id)
    )
    return SupplierDetail(
        party_id=party.id, name=party.name, roles=list(party.roles), tax_no=party.tax_no,
        phone=party.phone, email=party.email, address=party.address, note=party.note,
        profile=_profile_out(profile), contacts=[_contact_out(c) for c in contacts],
        documents=[_document_out(d, today) for d in documents],
    )  # fmt: skip


async def put_profile(
    session: AsyncSession, ctx: ServiceContext, party_id: uuid.UUID, data: ProfileIn
) -> ProfileOut:
    require(ctx, WRITE)
    party = await _party(session, ctx, party_id)
    profile = await session.scalar(
        select(SupplierProfile).where(SupplierProfile.party_id == party.id)
    )
    with ctx.acting():
        if profile is None:
            profile = SupplierProfile(org_id=ctx.org_id, party_id=party.id)
            session.add(profile)
        for key, value in data.model_dump().items():
            setattr(profile, key, value)
        await session.flush()
    return _profile_out(profile)


async def _contact(
    session: AsyncSession, ctx: ServiceContext, contact_id: uuid.UUID
) -> SupplierContact:
    contact = await session.get(SupplierContact, contact_id)
    if contact is None:
        raise NotFound("contact not found")
    check_org(ctx, contact.org_id)
    return contact


async def add_contact(
    session: AsyncSession, ctx: ServiceContext, party_id: uuid.UUID, data: ContactIn
) -> ContactOut:
    require(ctx, WRITE)
    party = await _party(session, ctx, party_id)
    contact = SupplierContact(org_id=ctx.org_id, party_id=party.id, **data.model_dump())
    with ctx.acting():
        session.add(contact)
        await session.flush()
    return _contact_out(contact)


async def update_contact(
    session: AsyncSession, ctx: ServiceContext, contact_id: uuid.UUID, data: ContactIn
) -> ContactOut:
    require(ctx, WRITE)
    contact = await _contact(session, ctx, contact_id)
    with ctx.acting():
        for key, value in data.model_dump().items():
            setattr(contact, key, value)
        await session.flush()
    return _contact_out(contact)


async def delete_contact(session: AsyncSession, ctx: ServiceContext, contact_id: uuid.UUID) -> None:
    require(ctx, WRITE)
    contact = await _contact(session, ctx, contact_id)
    with ctx.acting():
        await session.delete(contact)
        await session.flush()


async def _document(
    session: AsyncSession, ctx: ServiceContext, document_id: uuid.UUID
) -> SupplierDocument:
    doc = await session.get(SupplierDocument, document_id)
    if doc is None:
        raise NotFound("document not found")
    check_org(ctx, doc.org_id)
    return doc


class DocumentHasFiles(Conflict):
    """Remove the attached files first (they are evidence; deleting them is explicit)."""

    code = "document_has_files"


async def document_owner(
    session: AsyncSession, ctx: ServiceContext, entity_id: uuid.UUID
) -> uuid.UUID | None:
    """Attachable owner of `supplier.document` (D-109): org-level, so no project."""
    await _document(session, ctx, entity_id)
    return None


class DocumentDates(Conflict):
    """valid_until before issued_on."""

    code = "document_dates"


def _check_dates(data: SupplierDocumentIn) -> None:
    if data.issued_on and data.valid_until and data.valid_until < data.issued_on:
        raise DocumentDates("valid_until before issued_on")


async def add_document(
    session: AsyncSession, ctx: ServiceContext, party_id: uuid.UUID, data: SupplierDocumentIn
) -> SupplierDocumentOut:
    require(ctx, WRITE)
    _check_dates(data)
    party = await _party(session, ctx, party_id)
    doc = SupplierDocument(org_id=ctx.org_id, party_id=party.id, **data.model_dump())
    with ctx.acting():
        session.add(doc)
        await session.flush()
    return _document_out(doc, await local_today(session, ctx.org_id))


async def update_document(
    session: AsyncSession, ctx: ServiceContext, document_id: uuid.UUID, data: SupplierDocumentIn
) -> SupplierDocumentOut:
    require(ctx, WRITE)
    _check_dates(data)
    doc = await _document(session, ctx, document_id)
    with ctx.acting():
        for key, value in data.model_dump().items():
            setattr(doc, key, value)
        await session.flush()
    return _document_out(doc, await local_today(session, ctx.org_id))


async def delete_document(
    session: AsyncSession, ctx: ServiceContext, document_id: uuid.UUID
) -> None:
    require(ctx, WRITE)
    doc = await _document(session, ctx, document_id)
    if await files.list_attachments(session, ctx, entity=DOCUMENT_FILES, entity_id=doc.id):
        raise DocumentHasFiles(str(doc.id))
    with ctx.acting():
        await session.delete(doc)
        await session.flush()


async def categories(session: AsyncSession, ctx: ServiceContext) -> list[str]:
    """Categories in use, for pickers (case-insensitive unique, sorted)."""
    require(ctx, READ)
    rows = await session.scalars(
        select(func.unnest(SupplierProfile.categories)).where(SupplierProfile.org_id == ctx.org_id)
    )
    seen: dict[str, str] = {}
    for c in rows:
        seen.setdefault(c.casefold(), c)
    return sorted(seen.values(), key=str.casefold)

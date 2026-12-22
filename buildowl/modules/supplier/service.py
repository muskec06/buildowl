"""supplier service: the only interface other code uses. Permission checks happen here.

A supplier is a core company card (`core_party`) seen with this module's profile, contacts and
tracked documents; the card itself is written through core (`buildowl.core.parties`)."""

from __future__ import annotations

import re
import uuid
from collections import defaultdict
from datetime import date, timedelta
from typing import cast

from sqlalchemy import any_, func, literal, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc.supplier import (
    criterion_averages,
    delivery_record,
    evaluation_average,
    overall_average,
    score,
)
from buildowl.core import files
from buildowl.core.context import Conflict, NotFound, ServiceContext, check_org, require
from buildowl.core.models import Document, Party, Project, User
from buildowl.core.orgtime import local_today
from buildowl.core.parameters import get_parameters
from buildowl.core.providers import gather
from buildowl.modules.supplier.models import (
    SupplierContact,
    SupplierDocument,
    SupplierEvaluation,
    SupplierProfile,
)
from buildowl.modules.supplier.schemas import (
    ContactIn,
    ContactOut,
    DeliveryRecordOut,
    DocumentKind,
    EvaluationIn,
    EvaluationOut,
    EvaluationSummary,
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
ORDER_DELIVERIES = "supplier.order_deliveries"  # provider: approved orders of a firm
DOCUMENT_FILES = "supplier.document"  # attachable kind (manifest)
EXPIRING_DAYS = 30  # a document running out within this many days is "expiring"
MAX_ROWS = 20000  # whole list, like core's parties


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


# --- evaluation --------------------------------------------------------------------------

EVALUATE = "supplier.evaluate"
CRITERIA_PARAMETER = "supplier.criteria"  # org setting: comma-separated criterion codes
DEFAULT_CRITERIA = ("quality", "time", "price", "communication")
_CODE = re.compile(r"^[a-z][a-z0-9_]{0,31}$")


class InvalidScores(Conflict):
    """Scores must cover exactly the configured criteria, each an integer 1–5."""

    code = "invalid_scores"


class InvalidDocument(Conflict):
    """The evaluated document is missing or belongs to another project."""

    code = "invalid_document"


async def criteria(session: AsyncSession, org_id: uuid.UUID) -> list[str]:
    """Criterion codes from the org parameter `supplier.criteria`, else the defaults."""
    raw = (await get_parameters(session, org_id, None, CRITERIA_PARAMETER)).get(CRITERIA_PARAMETER)
    codes = [c.strip() for c in (raw or "").split(",") if c.strip()]
    codes = [c for c in dict.fromkeys(codes) if _CODE.match(c)]
    return codes or list(DEFAULT_CRITERIA)


def _evaluation_out(e: SupplierEvaluation, evaluator: str | None) -> EvaluationOut:
    scores = {k: int(v) for k, v in e.scores.items()}
    return EvaluationOut(
        id=e.id, project_id=e.project_id, document_id=e.document_id,
        evaluated_on=e.evaluated_on, scores=scores, average=evaluation_average(scores),
        note=e.note, evaluator_id=e.evaluator_id, evaluator_name=evaluator,
        created_at=e.created_at,
    )  # fmt: skip


async def evaluations(
    session: AsyncSession, ctx: ServiceContext, party_id: uuid.UUID,
    project_id: uuid.UUID | None = None,
) -> EvaluationSummary:  # fmt: skip
    """The firm's evaluations (newest first) with averages and its delivery record."""
    require(ctx, READ, project_id)
    party = await _party(session, ctx, party_id)
    query = (
        select(SupplierEvaluation, User.display_name)
        .outerjoin(User, User.id == SupplierEvaluation.evaluator_id)
        .where(SupplierEvaluation.org_id == ctx.org_id, SupplierEvaluation.party_id == party.id)
        .order_by(SupplierEvaluation.evaluated_on.desc(), SupplierEvaluation.created_at.desc())
    )
    if project_id is not None:
        query = query.where(SupplierEvaluation.project_id == project_id)
    items = [_evaluation_out(e, name) for e, name in (await session.execute(query)).all()]
    codes = await criteria(session, ctx.org_id)
    answers = await gather(session, ctx, ORDER_DELIVERIES, party_id=party.id, project_id=project_id)
    delivery: DeliveryRecordOut | None = None
    if answers:
        orders = [o for answer in answers for o in answer]
        record = delivery_record(orders, await local_today(session, ctx.org_id))
        delivery = DeliveryRecordOut(
            orders=record.orders, late=record.late, on_time=record.on_time,
            average_delay=record.average_delay,
        )  # fmt: skip
    scores = [i.scores for i in items]
    return EvaluationSummary(
        criteria=codes, count=len(items), average=overall_average(scores),
        by_criterion=criterion_averages(scores, codes), delivery=delivery, items=items,
    )  # fmt: skip


async def add_evaluation(
    session: AsyncSession, ctx: ServiceContext, party_id: uuid.UUID, data: EvaluationIn
) -> SupplierEvaluation:
    require(ctx, EVALUATE, data.project_id)
    party = await _party(session, ctx, party_id)
    project = await session.get(Project, data.project_id)
    if project is None or project.org_id != ctx.org_id:
        raise NotFound("project not found")
    codes = await criteria(session, ctx.org_id)
    if set(data.scores) != set(codes):
        raise InvalidScores(",".join(codes))
    try:
        scores = {c: score(data.scores[c]) for c in codes}
    except ValueError as error:
        raise InvalidScores(str(error)) from error
    if data.document_id is not None:
        doc = await session.get(Document, data.document_id)
        if doc is None or doc.org_id != ctx.org_id or doc.project_id != data.project_id:
            raise InvalidDocument(str(data.document_id))
    evaluation = SupplierEvaluation(
        org_id=ctx.org_id, party_id=party.id, project_id=data.project_id,
        document_id=data.document_id, evaluated_on=data.evaluated_on, scores=scores,
        note=data.note, evaluator_id=ctx.user_id,
    )  # fmt: skip
    with ctx.acting():
        session.add(evaluation)
        await session.flush()
    return evaluation


async def delete_evaluation(
    session: AsyncSession, ctx: ServiceContext, evaluation_id: uuid.UUID
) -> None:
    """The evaluator may withdraw their own evaluation; supplier.write may remove any."""
    evaluation = await session.get(SupplierEvaluation, evaluation_id)
    if evaluation is None:
        raise NotFound("evaluation not found")
    check_org(ctx, evaluation.org_id)
    require(ctx, EVALUATE, evaluation.project_id)
    if evaluation.evaluator_id != ctx.user_id:
        require(ctx, WRITE, evaluation.project_id)
    with ctx.acting():
        await session.delete(evaluation)
        await session.flush()

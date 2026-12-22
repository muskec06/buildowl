"""Contract closeout (D-127): extra work orders, retention releases and the final account.

Each is its own document (EKI / TIA / KHS) with the shared approve / return / cancel flow.
An approved extra work order changes the contract's current amount (calc.closeout); an
approved release is a payment target (finance); a live final account closes the contract
to new claims and extra work, an approved one marks it closed. Drafts are not edited:
cancel and create a new one."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import PaymentKind, money, summarize_contract
from buildowl.calc.closeout import final_account, releasable, retention_balance, total_extra_work
from buildowl.calc.money import ZERO
from buildowl.core import documents
from buildowl.core.context import Conflict, NotFound, ServiceContext, check_org
from buildowl.core.events import Event
from buildowl.core.models import Document
from buildowl.core.permissions import mask_amounts
from buildowl.modules.contract.models import (
    Claim,
    Contract,
    ExtraWork,
    FinalAccount,
    RetentionRelease,
)
from buildowl.modules.contract.schemas import (
    CloseoutOut,
    CloseoutTotals,
    ExtraWorkCreate,
    ExtraWorkOut,
    FinalAccountCreate,
    FinalAccountOut,
    RetentionReleaseCreate,
    RetentionReleaseOut,
)
from buildowl.modules.contract.service import (
    APPROVED,
    CLAIM_DOC,
    CONTRACT_DOC,
    EXTRA_DOC,
    FINAL_DOC,
    RELEASE_DOC,
    ContractClosed,
    HasClaims,
    _get_contract,
    _live_claims,
    _result,
    contract_terms,
    ensure_open,
    live_final_account,
    payments_by_contract,
)

CANCELLED = documents.Status.CANCELLED


class ContractNotApproved(Conflict):
    """Closeout documents need an approved contract."""

    code = "contract_not_approved"


class OpenItems(Conflict):
    """A final account needs every claim and extra work order approved or cancelled."""

    code = "contract_open_items"


class ReleaseExceeds(Conflict):
    """Releases may not exceed the retention withheld by approved claims."""

    code = "contract_release_exceeds"


# --- helpers ---------------------------------------------------------------------------


async def _approved_contract(
    session: AsyncSession, ctx: ServiceContext, contract_id: uuid.UUID, permission: str
) -> Contract:
    contract = await _get_contract(session, ctx, contract_id, permission)
    doc = await documents.lock_document(session, ctx, CONTRACT_DOC, contract)
    if doc.status != documents.Status.APPROVED:
        raise ContractNotApproved(str(contract.id))
    return contract


async def _get_child[M: (ExtraWork, RetentionRelease, FinalAccount)](
    session: AsyncSession, ctx: ServiceContext, model: type[M], entity_id: uuid.UUID,
    permission: str,
) -> tuple[M, Contract]:  # fmt: skip
    row = await session.get(model, entity_id)
    if row is None:
        raise NotFound("record not found")
    check_org(ctx, row.org_id)
    contract = await _get_contract(session, ctx, row.contract_id, permission)
    return row, contract


async def releasable_amount(
    session: AsyncSession, contract_id: uuid.UUID, exclude: uuid.UUID | None = None
) -> Decimal:
    """Retention of approved claims minus live releases (`exclude` left out), never negative."""
    return releasable(*await _retention_facts(session, contract_id, exclude))


async def _retention_facts(
    session: AsyncSession, contract_id: uuid.UUID, exclude: uuid.UUID | None = None
) -> tuple[list[Decimal], list[Decimal]]:
    """(retention of each approved claim, amount of each live release)."""
    retention = await session.scalars(
        select(Claim.retention)
        .join(Document, (Document.entity_id == Claim.id) & (Document.doc_type == CLAIM_DOC))
        .where(Claim.contract_id == contract_id, Document.status == documents.Status.APPROVED)
    )
    query = (
        select(RetentionRelease.amount)
        .join(
            Document,
            (Document.entity_id == RetentionRelease.id) & (Document.doc_type == RELEASE_DOC),
        )
        .where(RetentionRelease.contract_id == contract_id, Document.status != CANCELLED)
    )
    if exclude is not None:
        query = query.where(RetentionRelease.id != exclude)
    return list(retention), list(await session.scalars(query))


async def _approved_releases(session: AsyncSession, contract_id: uuid.UUID) -> Decimal:
    total = await session.scalar(
        select(func.coalesce(func.sum(RetentionRelease.amount), 0))
        .join(
            Document,
            (Document.entity_id == RetentionRelease.id) & (Document.doc_type == RELEASE_DOC),
        )
        .where(
            RetentionRelease.contract_id == contract_id,
            Document.status == documents.Status.APPROVED,
        )
    )
    return money(total or ZERO)


async def _open_extra_works(session: AsyncSession, contract_id: uuid.UUID) -> bool:
    hit = await session.scalar(
        select(ExtraWork.id)
        .join(Document, (Document.entity_id == ExtraWork.id) & (Document.doc_type == EXTRA_DOC))
        .where(
            ExtraWork.contract_id == contract_id,
            Document.status.in_((documents.Status.DRAFT, documents.Status.PENDING)),
        )
        .limit(1)
    )
    return hit is not None


# --- extra work orders -----------------------------------------------------------------


async def create_extra_work(
    session: AsyncSession, ctx: ServiceContext, contract_id: uuid.UUID, data: ExtraWorkCreate
) -> tuple[ExtraWork, Document]:
    contract = await _approved_contract(session, ctx, contract_id, "contract.write")
    await ensure_open(session, contract)
    row = ExtraWork(
        org_id=ctx.org_id, project_id=contract.project_id, contract_id=contract.id,
        order_date=data.order_date, amount=money(data.amount), description=data.description,
    )  # fmt: skip
    with ctx.acting():
        session.add(row)
        await session.flush()
        doc = await documents.create_document(session, ctx, EXTRA_DOC, row.id, row.project_id)
    return row, doc


async def submit_extra_work(
    session: AsyncSession, ctx: ServiceContext, extra_id: uuid.UUID
) -> Document:
    """Approval limits use the order's absolute amount."""
    row, contract = await _get_child(session, ctx, ExtraWork, extra_id, "contract.write")
    doc = await documents.lock_document(session, ctx, EXTRA_DOC, row)
    await documents.lock_document(session, ctx, CONTRACT_DOC, contract)
    await ensure_open(session, contract)
    return await documents.submit(session, ctx, doc, amount=abs(money(row.amount)))


# --- retention releases ----------------------------------------------------------------


async def create_release(
    session: AsyncSession, ctx: ServiceContext, contract_id: uuid.UUID,
    data: RetentionReleaseCreate,
) -> tuple[RetentionRelease, Document]:  # fmt: skip
    """Allowed after the final account too (retention usually comes back later)."""
    contract = await _approved_contract(session, ctx, contract_id, "contract.claim.write")
    amount = money(data.amount)
    if amount > await releasable_amount(session, contract.id):
        raise ReleaseExceeds(str(contract.id))
    row = RetentionRelease(
        org_id=ctx.org_id, project_id=contract.project_id, contract_id=contract.id,
        release_date=data.release_date, amount=amount, note=data.note,
    )  # fmt: skip
    with ctx.acting():
        session.add(row)
        await session.flush()
        doc = await documents.create_document(session, ctx, RELEASE_DOC, row.id, row.project_id)
    return row, doc


async def submit_release(
    session: AsyncSession, ctx: ServiceContext, release_id: uuid.UUID
) -> Document:
    row, contract = await _get_child(
        session, ctx, RetentionRelease, release_id, "contract.claim.write"
    )
    doc = await documents.lock_document(session, ctx, RELEASE_DOC, row)
    await documents.lock_document(session, ctx, CONTRACT_DOC, contract)
    if money(row.amount) > await releasable_amount(session, contract.id, exclude=row.id):
        raise ReleaseExceeds(str(contract.id))
    return await documents.submit(session, ctx, doc, amount=money(row.amount))


# --- final account ---------------------------------------------------------------------


async def _snapshot(
    session: AsyncSession, ctx: ServiceContext, contract: Contract, row: FinalAccount
) -> None:
    """Fill `row` with the contract's figures (approved claims, orders, releases and
    payments) as of `row.account_date`; refuses while claims or orders are still open."""
    claims = await _live_claims(session, contract.id)
    if claims:
        statuses = set(
            await session.scalars(
                select(Document.status).where(
                    Document.doc_type == CLAIM_DOC,
                    Document.entity_id.in_([c.id for c in claims]),
                )
            )
        )
        if statuses - {documents.Status.APPROVED}:
            raise OpenItems(str(contract.id))
    if await _open_extra_works(session, contract.id):
        raise OpenItems(str(contract.id))
    payments = (await payments_by_contract(session, ctx, [contract.id], APPROVED))[contract.id]
    terms = await contract_terms(session, contract)
    summary = summarize_contract(terms, [_result(c) for c in claims], payments, row.account_date)
    release_paid = sum((money(p.amount) for p in payments if p.kind is PaymentKind.RETENTION), ZERO)
    account = final_account(summary, await _approved_releases(session, contract.id), release_paid)
    for field in account.__dataclass_fields__:
        if field != "notes":
            setattr(row, field, getattr(account, field))
    row.notes = ",".join(str(n) for n in account.notes)


async def create_final_account(
    session: AsyncSession, ctx: ServiceContext, contract_id: uuid.UUID, data: FinalAccountCreate
) -> tuple[FinalAccount, Document]:
    contract = await _approved_contract(session, ctx, contract_id, "contract.write")
    await ensure_open(session, contract)
    row = FinalAccount(
        org_id=ctx.org_id, project_id=contract.project_id, contract_id=contract.id,
        account_date=data.account_date, note=data.note,
    )  # fmt: skip
    await _snapshot(session, ctx, contract, row)
    with ctx.acting():
        session.add(row)
        await session.flush()
        doc = await documents.create_document(session, ctx, FINAL_DOC, row.id, row.project_id)
    return row, doc


async def submit_final_account(
    session: AsyncSession, ctx: ServiceContext, account_id: uuid.UUID
) -> Document:
    """Figures are taken again before sending; approval limits use the current amount."""
    row, contract = await _get_child(session, ctx, FinalAccount, account_id, "contract.write")
    doc = await documents.lock_document(session, ctx, FINAL_DOC, row)
    await documents.lock_document(session, ctx, CONTRACT_DOC, contract)
    if doc.status == documents.Status.DRAFT:
        with ctx.acting():
            await _snapshot(session, ctx, contract, row)
            await session.flush()
    return await documents.submit(session, ctx, doc, amount=money(row.current_amount))


# --- read ------------------------------------------------------------------------------


async def _with_docs[M: (ExtraWork, RetentionRelease)](
    session: AsyncSession, model: type[M], doc_type: str, contract_id: uuid.UUID, order: object
) -> list[tuple[M, Document]]:
    rows = await session.execute(
        select(model, Document)
        .join(Document, (Document.entity_id == model.id) & (Document.doc_type == doc_type))
        .where(model.contract_id == contract_id)
        .order_by(order, model.created_at)  # type: ignore[arg-type]
    )
    return [(m, d) for m, d in rows.all()]


def _extra_out(ctx: ServiceContext, e: ExtraWork, doc: Document) -> ExtraWorkOut:
    out = ExtraWorkOut(
        id=e.id, contract_id=e.contract_id, order_date=e.order_date, amount=e.amount,
        description=e.description, document_id=doc.id, number_series=doc.number,
        status=doc.status,
    )  # fmt: skip
    return mask_amounts(out, ctx, e.project_id)


def _release_out(ctx: ServiceContext, r: RetentionRelease, doc: Document) -> RetentionReleaseOut:
    out = RetentionReleaseOut(
        id=r.id, contract_id=r.contract_id, release_date=r.release_date, amount=r.amount,
        note=r.note, document_id=doc.id, number_series=doc.number, status=doc.status,
    )  # fmt: skip
    return mask_amounts(out, ctx, r.project_id)


def final_account_out(ctx: ServiceContext, row: FinalAccount, doc: Document) -> FinalAccountOut:
    fields = {f: getattr(row, f) for f in FinalAccountOut.model_fields if hasattr(row, f)}
    fields |= {"document_id": doc.id, "number_series": doc.number, "status": doc.status}
    fields["notes"] = [n for n in row.notes.split(",") if n]
    return mask_amounts(FinalAccountOut.model_validate(fields), ctx, row.project_id)


async def get_closeout(
    session: AsyncSession, ctx: ServiceContext, contract_id: uuid.UUID
) -> CloseoutOut:
    contract = await _get_contract(session, ctx, contract_id, "contract.read")
    pid = contract.project_id
    extras = await _with_docs(session, ExtraWork, EXTRA_DOC, contract.id, ExtraWork.order_date)
    releases = await _with_docs(
        session, RetentionRelease, RELEASE_DOC, contract.id, RetentionRelease.release_date
    )
    live = await live_final_account(session, contract.id)
    approved_extra = [e.amount for e, d in extras if d.status == documents.Status.APPROVED]
    return CloseoutOut(
        contract_id=contract.id,
        extra_works=[_extra_out(ctx, e, d) for e, d in extras],
        releases=[_release_out(ctx, r, d) for r, d in releases],
        final_account=None if live is None else final_account_out(ctx, *live),
        totals=mask_amounts(
            CloseoutTotals(
                extra_work=total_extra_work(ZERO, approved_extra),
                releasable=await releasable_amount(session, contract.id),
            ),
            ctx,
            pid,
        ),
        closed=live is not None and live[1].status == documents.Status.APPROVED,
    )


Record = ExtraWorkOut | RetentionReleaseOut | FinalAccountOut


async def get_record(
    session: AsyncSession, ctx: ServiceContext, entity_id: uuid.UUID
) -> tuple[str, Record, Contract, Document]:
    """One closeout document by its entity id: (kind = doc type code, body, contract, doc)."""
    for model, doc_type in (
        (ExtraWork, EXTRA_DOC),
        (RetentionRelease, RELEASE_DOC),
        (FinalAccount, FINAL_DOC),
    ):
        row = await session.get(model, entity_id)
        if row is None:
            continue
        check_org(ctx, row.org_id)
        contract = await _get_contract(session, ctx, row.contract_id, "contract.read")
        doc = await documents.get_document(session, ctx, doc_type, row.id)
        if isinstance(row, ExtraWork):
            body: Record = _extra_out(ctx, row, doc)
        elif isinstance(row, RetentionRelease):
            body = _release_out(ctx, row, doc)
        else:
            body = final_account_out(ctx, row, doc)
        return doc_type, body, contract, doc
    raise NotFound("record not found")


async def is_closed(session: AsyncSession, contract_id: uuid.UUID) -> bool:
    live = await live_final_account(session, contract_id)
    return live is not None and live[1].status == documents.Status.APPROVED


# --- vetoes (subscriptions) ------------------------------------------------------------


async def _contract_of(
    session: AsyncSession, model: type[Claim] | type[ExtraWork], event: Event
) -> uuid.UUID | None:
    row = await session.get(model, uuid.UUID(str(event.payload["entity_id"])))
    return None if row is None else row.contract_id


async def on_claim_cancelled(event: Event, session: AsyncSession) -> None:
    """Veto: claims of a contract with a live final account stay; so does a claim whose
    retention live releases already return."""
    contract_id = await _contract_of(session, Claim, event)
    if contract_id is None:
        return
    await documents.lock_entities(session, event.org_id, [contract_id])
    if await live_final_account(session, contract_id) is not None:
        raise ContractClosed(str(contract_id))
    if retention_balance(*await _retention_facts(session, contract_id)) < 0:
        raise ReleaseExceeds(str(contract_id))


async def on_extra_work_cancelled(event: Event, session: AsyncSession) -> None:
    """Veto: extra work of a contract with a live final account stays."""
    contract_id = await _contract_of(session, ExtraWork, event)
    if contract_id is None:
        return
    await documents.lock_entities(session, event.org_id, [contract_id])
    if await live_final_account(session, contract_id) is not None:
        raise ContractClosed(str(contract_id))


async def has_live_closeout(session: AsyncSession, contract_ids: Sequence[uuid.UUID]) -> bool:
    for model, doc_type in (
        (ExtraWork, EXTRA_DOC),
        (RetentionRelease, RELEASE_DOC),
        (FinalAccount, FINAL_DOC),
    ):
        hit = await session.scalar(
            select(model.id)
            .join(Document, (Document.entity_id == model.id) & (Document.doc_type == doc_type))
            .where(model.contract_id.in_(contract_ids), Document.status != CANCELLED)
            .limit(1)
        )
        if hit is not None:
            return True
    return False


async def on_contract_cancelled(event: Event, session: AsyncSession) -> None:
    """Veto: a contract with live extra work, releases or a final account stays."""
    contract_id = uuid.UUID(str(event.payload["entity_id"]))
    if await has_live_closeout(session, [contract_id]):
        raise HasClaims(str(contract_id))

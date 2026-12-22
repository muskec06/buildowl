"""contract service: other modules call only this; permission checks here.

Every amount is produced by buildowl.calc; this layer only loads inputs and stores results.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import (
    ClaimOverrides,
    ClaimRates,
    ClaimResult,
    ContractTerms,
    Payment,
    PaymentKind,
    PaymentTarget,
    advance_rate,
    calculate_claim,
    contract_warnings,
    money,
    summarize_contract,
)
from buildowl.calc.closeout import total_extra_work
from buildowl.calc.cost import CostSource, SourceLine
from buildowl.calc.money import ZERO
from buildowl.core import documents
from buildowl.core.context import Conflict, NotFound, ServiceContext, check_org, require
from buildowl.core.events import Event, bus
from buildowl.core.listing import ListColumn, Start, list_page, status_column
from buildowl.core.models import CostCode, Document, Party, Project
from buildowl.core.modules import enabled_modules
from buildowl.core.parameters import get_decimal_parameters
from buildowl.core.permissions import AMOUNTS_READ, mask_amounts
from buildowl.core.providers import gather
from buildowl.modules.contract import events
from buildowl.modules.contract.models import (
    Claim,
    Contract,
    ExtraWork,
    FinalAccount,
    RetentionRelease,
)
from buildowl.modules.contract.schemas import (
    ClaimCreate,
    ClaimFilter,
    ClaimUpdate,
    ClaimWarning,
    ContractCreate,
    ContractFilter,
    ContractSummaryOut,
    ContractUpdate,
)

RATE_KEYS = ("retention", "overhead", "vat", "withholding", "stamp")
CONTRACT_DOC = "contract.contract"
CLAIM_DOC = "contract.claim"
EXTRA_DOC = "contract.extra_work"
RELEASE_DOC = "contract.retention_release"
FINAL_DOC = "contract.final_account"
APPROVED = (documents.Status.APPROVED,)
PAYMENTS = "contract.payments"  # answered by a payments module (finance), D-103
LIVE_STATUSES = ("draft", "pending", "approved")


async def payments_by_contract(
    session: AsyncSession, ctx: ServiceContext, contract_ids: Sequence[uuid.UUID],
    statuses: Sequence[str] = LIVE_STATUSES,
) -> dict[uuid.UUID, list[Payment]]:  # fmt: skip
    """Payments allocated to each contract (advance / claim), from whichever enabled module
    provides them; none when no payments module is on."""
    merged: dict[uuid.UUID, list[Payment]] = {cid: [] for cid in contract_ids}
    if not contract_ids:
        return merged
    for answer in await gather(
        session, ctx, PAYMENTS, contract_ids=list(contract_ids), statuses=list(statuses)
    ):
        for cid, items in answer.items():
            merged.setdefault(cid, []).extend(items)
    return merged


async def _get_contract(
    session: AsyncSession, ctx: ServiceContext, contract_id: uuid.UUID, permission: str
) -> Contract:
    contract = await session.get(Contract, contract_id)
    if contract is None:
        raise NotFound("contract not found")
    check_org(ctx, contract.org_id)
    require(ctx, permission, contract.project_id)
    return contract


async def _publish(
    session: AsyncSession, ctx: ServiceContext, name: str, project_id: uuid.UUID, **payload: str
) -> None:
    event = Event(name, ctx.org_id, payload, project_id=project_id, actor_id=ctx.user_id)
    await bus.publish(event, session, await enabled_modules(session, ctx.org_id))


async def claim_rates(session: AsyncSession, contract: Contract) -> ClaimRates:
    """Contract override → project parameter → org parameter → calc default."""
    params = await get_decimal_parameters(session, contract.org_id, contract.project_id, "rate.")
    defaults = ClaimRates()
    values: dict[str, Decimal] = {}
    for key in RATE_KEYS:
        own: Decimal | None = getattr(contract, f"{key}_rate")
        default: Decimal = getattr(defaults, key)
        fallback = params.get(f"rate.{key}", default)
        values[key] = fallback if own is None else own
    return ClaimRates(advance=advance_rate(contract.advance, contract.amount), **values)


async def extra_orders(
    session: AsyncSession, contract_ids: Sequence[uuid.UUID], statuses: Sequence[str] = APPROVED
) -> dict[uuid.UUID, list[Decimal]]:
    """Amounts of the extra work orders of each contract whose document is in `statuses`."""
    found: dict[uuid.UUID, list[Decimal]] = {i: [] for i in contract_ids}
    if not contract_ids:
        return found
    rows = await session.execute(
        select(ExtraWork.contract_id, ExtraWork.amount)
        .join(Document, (Document.entity_id == ExtraWork.id) & (Document.doc_type == EXTRA_DOC))
        .where(ExtraWork.contract_id.in_(contract_ids), Document.status.in_(statuses))
    )
    for contract_id, amount in rows.all():
        found[contract_id].append(amount)
    return found


async def contract_terms(session: AsyncSession, contract: Contract) -> ContractTerms:
    return _terms(contract, (await extra_orders(session, [contract.id]))[contract.id])


class ContractClosed(Conflict):
    """A final account is under way or approved: no new claims or extra work."""

    code = "contract_closed"


async def live_final_account(
    session: AsyncSession, contract_id: uuid.UUID
) -> tuple[FinalAccount, Document] | None:
    row = (
        await session.execute(
            select(FinalAccount, Document)
            .join(
                Document,
                (Document.entity_id == FinalAccount.id) & (Document.doc_type == FINAL_DOC),
            )
            .where(
                FinalAccount.contract_id == contract_id,
                Document.status != documents.Status.CANCELLED,
            )
            .limit(1)
        )
    ).first()
    return None if row is None else (row[0], row[1])


async def ensure_open(session: AsyncSession, contract: Contract) -> None:
    if await live_final_account(session, contract.id) is not None:
        raise ContractClosed(str(contract.id))


def _terms(contract: Contract, extra: Sequence[Decimal] = ()) -> ContractTerms:
    return ContractTerms(
        amount=contract.amount,
        extra_work=total_extra_work(contract.extra_work, extra),
        advance=contract.advance,
        barter_amount=contract.barter_amount,
        end_date=contract.end_date,
    )


def _result(claim: Claim) -> ClaimResult:
    return ClaimResult(
        gross=claim.gross,
        retention=claim.retention,
        overhead=claim.overhead,
        advance_offset=claim.advance_offset,
        barter=claim.barter,
        stamp=claim.stamp,
        other=claim.other,
        total_deductions=claim.total_deductions,
        net=claim.net,
        vat=claim.vat,
        withholding=claim.withholding,
        payable=claim.payable,
    )


class DuplicateNumber(Conflict):
    """Another contract of the project already has this number."""

    code = "duplicate_number"


class HasClaims(Conflict):
    """A contract with live (not cancelled) claims cannot be corrected or cancelled (D-076)."""

    code = "contract_has_claims"


class ContractCancelled(Conflict):
    """No new claims on a cancelled contract."""

    code = "contract_cancelled"


async def _check_refs(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID, party_id: uuid.UUID,
    unit_id: uuid.UUID | None,
) -> None:  # fmt: skip
    project = await session.get(Project, project_id)
    party = await session.get(Party, party_id)
    unit = await session.get(CostCode, unit_id) if unit_id else None
    for record in (project, party, unit):
        if record is not None:
            check_org(ctx, record.org_id)
    if project is None or party is None or (unit_id and unit is None):
        raise NotFound("project, party or unit not found")


async def _check_number(
    session: AsyncSession, project_id: uuid.UUID, number: str, own: uuid.UUID | None = None
) -> None:
    query = select(Contract.id).where(Contract.project_id == project_id, Contract.number == number)
    if own is not None:
        query = query.where(Contract.id != own)
    if await session.scalar(query) is not None:
        raise DuplicateNumber(number)


async def _insert_contract(
    session: AsyncSession, ctx: ServiceContext, data: ContractCreate
) -> Contract:
    require(ctx, "contract.write", data.project_id)
    await _check_refs(session, ctx, data.project_id, data.party_id, data.unit_id)
    await _check_number(session, data.project_id, data.number)
    contract = Contract(org_id=ctx.org_id, **data.model_dump())
    with ctx.acting():
        session.add(contract)
        await session.flush()
    return contract


async def create_contract(
    session: AsyncSession, ctx: ServiceContext, data: ContractCreate
) -> Contract:
    contract = await _insert_contract(session, ctx, data)
    with ctx.acting():
        await documents.create_document(
            session, ctx, CONTRACT_DOC, contract.id, contract.project_id
        )
    await _publish(
        session, ctx, events.CONTRACT_CREATED, contract.project_id, contract_id=str(contract.id)
    )
    return contract


async def get_contract(
    session: AsyncSession, ctx: ServiceContext, contract_id: uuid.UUID
) -> tuple[Contract, Document]:
    contract = await _get_contract(session, ctx, contract_id, "contract.read")
    return contract, await documents.get_document(session, ctx, CONTRACT_DOC, contract.id)


def _readable_projects(ctx: ServiceContext) -> list[uuid.UUID] | None:
    """None = every project (org-wide permission)."""
    if ctx.can("contract.read"):
        return None
    return [pid for pid, perms in ctx.project_permissions.items() if "contract.read" in perms]


async def list_contracts(
    session: AsyncSession,
    ctx: ServiceContext,
    filters: ContractFilter,
    *,
    after: Start | None = None,
    limit: int = 50,
) -> list[tuple[Contract, Document, datetime]]:
    """Contracts with their document, newest change (contract or document) first.

    `after` is the (changed_at, id) of the last row of the previous page."""
    changed = func.greatest(Contract.updated_at, Document.updated_at).label("changed_at")
    query = (
        select(Contract, Document, changed)
        .join(
            Document,
            (Document.entity_id == Contract.id) & (Document.doc_type == CONTRACT_DOC),
        )
        .where(Contract.org_id == ctx.org_id)
    )
    if filters.project_id is not None:
        require(ctx, "contract.read", filters.project_id)
        query = query.where(Contract.project_id == filters.project_id)
    else:
        projects = _readable_projects(ctx)
        if projects is not None:
            query = query.where(Contract.project_id.in_(projects))
    if filters.party_id is not None:
        query = query.where(Contract.party_id == filters.party_id)
    if filters.unit_id is not None:
        query = query.where(Contract.unit_id == filters.unit_id)
    if filters.status is not None:
        query = query.where(Document.status == filters.status)
    if filters.updated_after is not None:
        query = query.where(changed > filters.updated_after)
    query = query.outerjoin(Party, Party.id == Contract.party_id).outerjoin(
        CostCode, CostCode.id == Contract.unit_id
    )
    columns = {
        "number": ListColumn(Contract.number),
        "party": ListColumn(Party.name),
        "unit": ListColumn(CostCode.name),
        "contract_date": ListColumn(Contract.contract_date, "date"),
        "end_date": ListColumn(Contract.end_date, "date"),
        "amount": ListColumn(Contract.amount, "money"),
        "number_series": ListColumn(Document.number),
        "status": status_column(Document.status),
    }
    query = list_page(
        query, filters, columns, changed=changed, key=Contract.id, after=after, limit=limit,
        amounts=ctx.can(AMOUNTS_READ, filters.project_id),
    )  # fmt: skip
    return [(c, d, at) for c, d, at in (await session.execute(query)).all()]


async def update_contract(
    session: AsyncSession, ctx: ServiceContext, contract_id: uuid.UUID, data: ContractUpdate
) -> Contract:
    """Change a draft contract (only fields that were sent)."""
    contract = await _get_contract(session, ctx, contract_id, "contract.write")
    doc = await documents.lock_document(session, ctx, CONTRACT_DOC, contract)
    documents.ensure_editable(doc)
    changes = data.model_dump(exclude_unset=True)
    party_id = changes.get("party_id", contract.party_id)
    unit_id = changes.get("unit_id", contract.unit_id)
    await _check_refs(session, ctx, contract.project_id, party_id, unit_id)
    if "number" in changes:
        await _check_number(session, contract.project_id, changes["number"], contract.id)
    with ctx.acting():
        for name, value in changes.items():
            setattr(contract, name, value)
        await session.flush()
    return contract


async def correct_contract(
    session: AsyncSession,
    ctx: ServiceContext,
    contract_id: uuid.UUID,
    changes: ContractUpdate,
    reason: str,
) -> tuple[Contract, Document]:
    """Correction = cancel + new draft linked to the old one (D-076).

    The new contract copies the old one with `changes` applied; without a new number it gets
    `<number>/R<n>` (contract numbers are unique per project, cancelled ones included)."""
    old = await _get_contract(session, ctx, contract_id, "contract.write")
    old_doc = await documents.lock_document(session, ctx, CONTRACT_DOC, old)
    if await _live_claims(session, old.id):
        raise HasClaims(str(old.id))
    data = {f: getattr(old, f) for f in ContractCreate.model_fields} | changes.model_dump(
        exclude_unset=True
    )
    if "number" not in changes.model_fields_set:
        data["number"] = await _revision_number(session, old)
    new = await _insert_contract(session, ctx, ContractCreate.model_validate(data))
    new_doc = await documents.correct(session, ctx, old_doc, new.id, reason)
    await _publish(session, ctx, events.CONTRACT_CREATED, new.project_id, contract_id=str(new.id))
    return new, new_doc


async def _revision_number(session: AsyncSession, old: Contract) -> str:
    base = old.number.split("/R")[0]
    taken = set(
        await session.scalars(
            select(Contract.number).where(
                Contract.project_id == old.project_id, Contract.number.like(f"{base}/R%")
            )
        )
    )
    n = 1
    while f"{base}/R{n}" in taken:
        n += 1
    return f"{base}/R{n}"


def _live_claims_query(contract_id: uuid.UUID) -> Select[Claim]:
    return (
        select(Claim)
        .join(Document, (Document.entity_id == Claim.id) & (Document.doc_type == CLAIM_DOC))
        .where(Claim.contract_id == contract_id, Document.status != documents.Status.CANCELLED)
        .order_by(Claim.period_end, Claim.created_at)
    )


async def _live_claims(session: AsyncSession, contract_id: uuid.UUID) -> list[Claim]:
    """Claims of the contract that are not cancelled (they count in totals)."""
    return list(await session.scalars(_live_claims_query(contract_id)))


async def on_contract_cancelled(event: Event, session: AsyncSession) -> None:
    """Veto: a contract with live claims cannot be cancelled (rolls the cancel back)."""
    if await _live_claims(session, uuid.UUID(str(event.payload["entity_id"]))):
        raise HasClaims(str(event.payload["entity_id"]))


async def _calculate(session: AsyncSession, contract: Contract, data: ClaimCreate) -> ClaimResult:
    overrides = ClaimOverrides(
        retention=data.retention_manual,
        overhead=data.overhead_manual,
        advance_offset=data.advance_offset_manual,
        stamp=data.stamp_manual,
        vat=data.vat_manual,
        withholding=data.withholding_manual,
    )
    return calculate_claim(
        data.gross,
        await claim_rates(session, contract),
        barter=data.barter,
        other=data.other,
        overrides=overrides,
    )


def _apply(claim: Claim, data: ClaimCreate, result: ClaimResult) -> None:
    for name in ClaimCreate.model_fields:
        setattr(claim, name, getattr(data, name))
    for name in ClaimResult.__dataclass_fields__:
        setattr(claim, name, getattr(result, name))


def _claim_input(claim: Claim) -> ClaimCreate:
    return ClaimCreate.model_validate({f: getattr(claim, f) for f in ClaimCreate.model_fields})


async def _insert_claim(
    session: AsyncSession, ctx: ServiceContext, contract: Contract, data: ClaimCreate
) -> Claim:
    doc = await documents.lock_document(session, ctx, CONTRACT_DOC, contract)
    if doc.status == documents.Status.CANCELLED:
        raise ContractCancelled(str(contract.id))
    await ensure_open(session, contract)
    claim = Claim(org_id=ctx.org_id, project_id=contract.project_id, contract_id=contract.id)
    _apply(claim, data, await _calculate(session, contract, data))
    with ctx.acting():
        session.add(claim)
        await session.flush()
    return claim


async def _claim_recorded(
    session: AsyncSession, ctx: ServiceContext, contract: Contract, claim: Claim
) -> None:
    await _publish(
        session, ctx, events.CLAIM_RECORDED, contract.project_id, contract_id=str(contract.id),
        claim_id=str(claim.id), period_end=claim.period_end.isoformat(), gross=str(claim.gross),
        payable=str(claim.payable),
    )  # fmt: skip


async def record_claim(
    session: AsyncSession, ctx: ServiceContext, contract_id: uuid.UUID, data: ClaimCreate
) -> Claim:
    contract = await _get_contract(session, ctx, contract_id, "contract.claim.write")
    claim = await _insert_claim(session, ctx, contract, data)
    with ctx.acting():
        await documents.create_document(session, ctx, CLAIM_DOC, claim.id, claim.project_id)
    await _claim_recorded(session, ctx, contract, claim)
    return claim


async def _get_claim(
    session: AsyncSession, ctx: ServiceContext, claim_id: uuid.UUID, permission: str
) -> tuple[Claim, Contract]:
    claim = await session.get(Claim, claim_id)
    if claim is None:
        raise NotFound("claim not found")
    check_org(ctx, claim.org_id)
    contract = await _get_contract(session, ctx, claim.contract_id, permission)
    return claim, contract


async def get_claim_with_contract(
    session: AsyncSession, ctx: ServiceContext, claim_id: uuid.UUID
) -> tuple[Claim, Document, Contract]:
    claim, contract = await _get_claim(session, ctx, claim_id, "contract.read")
    doc = await documents.get_document(session, ctx, CLAIM_DOC, claim.id)
    return claim, doc, contract


async def get_claim(
    session: AsyncSession, ctx: ServiceContext, claim_id: uuid.UUID
) -> tuple[Claim, Document]:
    claim, _ = await _get_claim(session, ctx, claim_id, "contract.read")
    return claim, await documents.get_document(session, ctx, CLAIM_DOC, claim.id)


async def preview_claim(
    session: AsyncSession, ctx: ServiceContext, contract_id: uuid.UUID, data: ClaimCreate,
    today: date, replaces: uuid.UUID | None = None,
) -> tuple[ClaimResult, list[str]]:  # fmt: skip
    """Calculation and warnings of a claim without saving it (form preview)."""
    contract = await _get_contract(session, ctx, contract_id, "contract.claim.write")
    result = await _calculate(session, contract, data)
    others = [c for c in await _live_claims(session, contract.id) if c.id != replaces]
    payments = (await payments_by_contract(session, ctx, [contract.id]))[contract.id]
    terms = await contract_terms(session, contract)
    return result, _claim_warnings(terms, others, data.period_end, result, today, payments)


def _claim_warnings(
    terms: ContractTerms, others: Sequence[Claim], period_end: date, result: ClaimResult,
    today: date, payments: Sequence[Payment],
) -> list[str]:  # fmt: skip
    """Contract warnings (calc) with this claim included, then claim-order warnings (D-079)."""
    summary = summarize_contract(terms, [*map(_result, others), result], payments, today)
    found: list[str] = [str(w) for w in contract_warnings(terms, summary)]
    if any(c.period_end == period_end for c in others):
        found.append(ClaimWarning.PERIOD_DUPLICATE)
    if others and period_end < max(c.period_end for c in others):
        found.append(ClaimWarning.PERIOD_BEFORE_LAST)
    return found


async def claim_warnings(
    session: AsyncSession, ctx: ServiceContext, claim: Claim, today: date
) -> list[str]:
    contract = await _get_contract(session, ctx, claim.contract_id, "contract.read")
    others = [c for c in await _live_claims(session, contract.id) if c.id != claim.id]
    payments = (await payments_by_contract(session, ctx, [contract.id]))[contract.id]
    terms = await contract_terms(session, contract)
    return _claim_warnings(terms, others, claim.period_end, _result(claim), today, payments)


async def update_claim(
    session: AsyncSession, ctx: ServiceContext, claim_id: uuid.UUID, changes: ClaimUpdate
) -> Claim:
    """Change a draft claim (fields sent) and recalculate it."""
    claim, contract = await _get_claim(session, ctx, claim_id, "contract.claim.write")
    documents.ensure_editable(await documents.lock_document(session, ctx, CLAIM_DOC, claim))
    data = ClaimCreate.model_validate(
        _claim_input(claim).model_dump() | changes.model_dump(exclude_unset=True)
    )
    result = await _calculate(session, contract, data)
    with ctx.acting():
        _apply(claim, data, result)
        await session.flush()
    return claim


async def correct_claim(
    session: AsyncSession, ctx: ServiceContext, claim_id: uuid.UUID, changes: ClaimUpdate,
    reason: str,
) -> tuple[Claim, Document]:  # fmt: skip
    """Correction = cancel + new draft claim (old inputs with `changes`) linked to the old one."""
    old, contract = await _get_claim(session, ctx, claim_id, "contract.claim.write")
    old_doc = await documents.lock_document(session, ctx, CLAIM_DOC, old)
    data = ClaimCreate.model_validate(
        _claim_input(old).model_dump() | changes.model_dump(exclude_unset=True)
    )
    new = await _insert_claim(session, ctx, contract, data)
    new_doc = await documents.correct(session, ctx, old_doc, new.id, reason)
    await _claim_recorded(session, ctx, contract, new)
    return new, new_doc


async def list_claims_page(
    session: AsyncSession,
    ctx: ServiceContext,
    filters: ClaimFilter,
    *,
    after: Start | None = None,
    limit: int = 50,
) -> list[tuple[Claim, Document, datetime, Contract]]:
    """Claims with their document and contract, newest change first (contract paging)."""
    changed = func.greatest(Claim.updated_at, Document.updated_at).label("changed_at")
    project_id = filters.project_id
    query = (
        select(Claim, Document, changed, Contract)
        .join(Document, (Document.entity_id == Claim.id) & (Document.doc_type == CLAIM_DOC))
        .join(Contract, Contract.id == Claim.contract_id)
        .where(Claim.org_id == ctx.org_id)
    )
    if filters.contract_id is not None:
        contract = await _get_contract(session, ctx, filters.contract_id, "contract.read")
        query = query.where(Claim.contract_id == contract.id)
        project_id = contract.project_id
    elif filters.project_id is not None:
        require(ctx, "contract.read", filters.project_id)
        query = query.where(Claim.project_id == filters.project_id)
    else:
        projects = _readable_projects(ctx)
        if projects is not None:
            query = query.where(Claim.project_id.in_(projects))
    if filters.period_from is not None:
        query = query.where(Claim.period_end >= filters.period_from)
    if filters.period_to is not None:
        query = query.where(Claim.period_end <= filters.period_to)
    if filters.status is not None:
        query = query.where(Document.status == filters.status)
    if filters.updated_after is not None:
        query = query.where(changed > filters.updated_after)
    query = query.outerjoin(Party, Party.id == Contract.party_id)
    columns = {
        "period_end": ListColumn(Claim.period_end, "date"),
        "contract_number": ListColumn(Contract.number),
        "party": ListColumn(Party.name),
        "claim_no": ListColumn(Claim.claim_no),
        "number_series": ListColumn(Document.number),
        "gross": ListColumn(Claim.gross, "money"),
        "total_deductions": ListColumn(Claim.total_deductions, "money"),
        "payable": ListColumn(Claim.payable, "money"),
        "status": status_column(Document.status),
    }
    query = list_page(
        query, filters, columns, changed=changed, key=Claim.id, after=after, limit=limit,
        amounts=ctx.can(AMOUNTS_READ, project_id),
    )  # fmt: skip
    return [(c, d, at, k) for c, d, at, k in (await session.execute(query)).all()]


async def submit_claim(session: AsyncSession, ctx: ServiceContext, claim_id: uuid.UUID) -> Document:
    """Send a claim for approval; approval limits use the gross claim amount (calc, D-066)."""
    claim, _ = await _get_claim(session, ctx, claim_id, "contract.claim.write")
    doc = await documents.lock_document(session, ctx, CLAIM_DOC, claim)
    return await documents.submit(session, ctx, doc, amount=claim.gross)


async def submit_contract(
    session: AsyncSession, ctx: ServiceContext, contract_id: uuid.UUID
) -> Document:
    """Send a contract for approval; approval limits use the contract amount (VAT excluded)."""
    contract = await _get_contract(session, ctx, contract_id, "contract.write")
    doc = await documents.lock_document(session, ctx, CONTRACT_DOC, contract)
    return await documents.submit(session, ctx, doc, amount=contract.amount)


async def list_claims(
    session: AsyncSession, ctx: ServiceContext, contract_id: uuid.UUID
) -> list[Claim]:
    await _get_contract(session, ctx, contract_id, "contract.read")
    rows = await session.scalars(
        select(Claim)
        .where(Claim.contract_id == contract_id, Claim.org_id == ctx.org_id)
        .order_by(Claim.period_end, Claim.created_at)
    )
    return list(rows)


async def contract_summary(
    session: AsyncSession,
    ctx: ServiceContext,
    contract_id: uuid.UUID,
    today: date,
    payments: Sequence[Payment] | None = None,
) -> ContractSummaryOut:
    """Summary via calc over live claims and live payments (`payments` overrides the latter)."""
    contract = await _get_contract(session, ctx, contract_id, "contract.read")
    claims = [_result(c) for c in await _live_claims(session, contract.id)]
    if payments is None:
        payments = (await payments_by_contract(session, ctx, [contract.id]))[contract.id]
    terms = await contract_terms(session, contract)
    summary = summarize_contract(terms, claims, payments, today)
    out = ContractSummaryOut(
        contract_id=contract.id,
        warnings=contract_warnings(terms, summary),
        **{f: getattr(summary, f) for f in summary.__dataclass_fields__},
    )
    return mask_amounts(out, ctx, contract.project_id)


async def payment_targets(
    session: AsyncSession, ctx: ServiceContext, *, keys: Sequence[tuple[str, uuid.UUID]]
) -> dict[tuple[str, uuid.UUID], PaymentTarget]:
    """Provider `finance.payment_targets`: claims (due = payable), contract advances
    (due = contract advance) and approved retention releases a payment can
    settle. Unknown or other-org ids are left out."""
    found: dict[tuple[str, uuid.UUID], PaymentTarget] = {}
    claim_ids = [i for k, i in keys if k == PaymentKind.CLAIM]
    contract_ids = [i for k, i in keys if k == PaymentKind.ADVANCE]
    contract_doc = Document.__table__.alias("contract_doc")
    if claim_ids:
        rows = await session.execute(
            select(Claim, Contract, Document.status, contract_doc.c.status)
            .join(Contract, Contract.id == Claim.contract_id)
            .join(Document, (Document.entity_id == Claim.id) & (Document.doc_type == CLAIM_DOC))
            .join(
                contract_doc,
                (contract_doc.c.entity_id == Contract.id)
                & (contract_doc.c.doc_type == CONTRACT_DOC),
            )
            .where(Claim.id.in_(claim_ids), Claim.org_id == ctx.org_id)
        )
        for claim, contract, claim_status, contract_status in rows.all():
            found[(PaymentKind.CLAIM, claim.id)] = PaymentTarget(
                kind=PaymentKind.CLAIM, id=claim.id, contract_id=contract.id,
                project_id=claim.project_id, party_id=contract.party_id,
                due=money(claim.payable),
                live=documents.Status.CANCELLED not in (claim_status, contract_status),
                contract_no=contract.number, period_end=claim.period_end, claim_no=claim.claim_no,
            )  # fmt: skip
    if contract_ids:
        rows2 = await session.execute(
            select(Contract, Document.status)
            .join(
                Document, (Document.entity_id == Contract.id) & (Document.doc_type == CONTRACT_DOC)
            )
            .where(Contract.id.in_(contract_ids), Contract.org_id == ctx.org_id)
        )
        for contract, contract_status in rows2.all():
            found[(PaymentKind.ADVANCE, contract.id)] = PaymentTarget(
                kind=PaymentKind.ADVANCE, id=contract.id, contract_id=contract.id,
                project_id=contract.project_id, party_id=contract.party_id,
                due=money(contract.advance), live=contract_status != documents.Status.CANCELLED,
                contract_no=contract.number,
            )  # fmt: skip
    release_ids = [i for k, i in keys if k == PaymentKind.RETENTION]
    if release_ids:
        rows3 = await session.execute(
            select(RetentionRelease, Contract, Document.status, contract_doc.c.status)
            .join(Contract, Contract.id == RetentionRelease.contract_id)
            .join(
                Document,
                (Document.entity_id == RetentionRelease.id) & (Document.doc_type == RELEASE_DOC),
            )
            .join(
                contract_doc,
                (contract_doc.c.entity_id == Contract.id)
                & (contract_doc.c.doc_type == CONTRACT_DOC),
            )
            .where(RetentionRelease.id.in_(release_ids), RetentionRelease.org_id == ctx.org_id)
        )
        for release, contract, release_status, contract_status in rows3.all():
            found[(PaymentKind.RETENTION, release.id)] = PaymentTarget(
                kind=PaymentKind.RETENTION, id=release.id, contract_id=contract.id,
                project_id=release.project_id, party_id=contract.party_id,
                due=money(release.amount),
                live=release_status == documents.Status.APPROVED
                and contract_status != documents.Status.CANCELLED,
                contract_no=contract.number, period_end=release.release_date,
            )  # fmt: skip
    return found


async def claim_payables(
    session: AsyncSession, ctx: ServiceContext, *, project_id: uuid.UUID
) -> dict[uuid.UUID, Decimal]:
    """Provider `finance.claim_payables`: payable (VAT included) of every approved claim of
    the project whose contract is not cancelled, by claim id."""
    contract_doc = Document.__table__.alias("contract_doc")
    rows = await session.execute(
        select(Claim.id, Claim.payable)
        .join(Document, (Document.entity_id == Claim.id) & (Document.doc_type == CLAIM_DOC))
        .join(
            contract_doc,
            (contract_doc.c.entity_id == Claim.contract_id)
            & (contract_doc.c.doc_type == CONTRACT_DOC),
        )
        .where(
            Claim.org_id == ctx.org_id,
            Claim.project_id == project_id,
            Document.status == documents.Status.APPROVED,
            contract_doc.c.status != documents.Status.CANCELLED,
        )
    )
    return {claim_id: money(payable) for claim_id, payable in rows.all()}


async def open_targets(
    session: AsyncSession, ctx: ServiceContext, *, project_id: uuid.UUID, party_id: uuid.UUID
) -> list[PaymentTarget]:
    """Provider `finance.open_targets`: what a payment to `party_id` in the project can settle:
    the advance of each live contract that has one, every live claim of those contracts and
    their approved retention releases."""
    keys: list[tuple[str, uuid.UUID]] = []
    contracts = (
        await session.execute(
            select(Contract.id, Contract.advance)
            .join(
                Document, (Document.entity_id == Contract.id) & (Document.doc_type == CONTRACT_DOC)
            )
            .where(
                Contract.org_id == ctx.org_id,
                Contract.project_id == project_id,
                Contract.party_id == party_id,
                Document.status != documents.Status.CANCELLED,
            )
        )
    ).all()
    keys += [(PaymentKind.ADVANCE, cid) for cid, advance in contracts if advance > 0]
    if contracts:
        claims = await session.scalars(
            select(Claim.id)
            .join(Document, (Document.entity_id == Claim.id) & (Document.doc_type == CLAIM_DOC))
            .where(
                Claim.contract_id.in_([cid for cid, _ in contracts]),
                Document.status != documents.Status.CANCELLED,
            )
        )
        keys += [(PaymentKind.CLAIM, i) for i in claims]
        releases = await session.scalars(
            select(RetentionRelease.id)
            .join(
                Document,
                (Document.entity_id == RetentionRelease.id) & (Document.doc_type == RELEASE_DOC),
            )
            .where(
                RetentionRelease.contract_id.in_([cid for cid, _ in contracts]),
                Document.status == documents.Status.APPROVED,
            )
        )
        keys += [(PaymentKind.RETENTION, i) for i in releases]
    found = await payment_targets(session, ctx, keys=keys)
    return sorted(
        found.values(),
        key=lambda t: (
            t.contract_no,
            [PaymentKind.ADVANCE, PaymentKind.CLAIM, PaymentKind.RETENTION].index(t.kind),
            t.period_end or date.min,
        ),
    )


async def project_targets(
    session: AsyncSession, ctx: ServiceContext, *, project_id: uuid.UUID
) -> list[PaymentTarget]:
    """Provider `finance.project_targets`: the advance of every live contract of the project,
    also when it has none agreed, and every live claim, oldest period first."""
    contracts = await session.scalars(
        select(Contract.id).where(Contract.org_id == ctx.org_id, Contract.project_id == project_id)
    )
    claims = await session.scalars(
        select(Claim.id)
        .where(Claim.org_id == ctx.org_id, Claim.project_id == project_id)
        .order_by(Claim.period_end, Claim.created_at, Claim.id)
    )
    keys: list[tuple[str, uuid.UUID]] = [(PaymentKind.ADVANCE, i) for i in contracts]
    keys += [(PaymentKind.CLAIM, i) for i in claims]
    found = await payment_targets(session, ctx, keys=keys)
    return [found[k] for k in keys if k in found and found[k].live]


async def cost_sources(
    session: AsyncSession, ctx: ServiceContext, *, project_id: uuid.UUID
) -> list[CostSource]:
    """Provider `cost.sources`: every approved contract of the project as a commitment
    (current amount = amount + extra work, on its unit cost code) with the gross of its
    approved claims as actual; its advance and claims are its payment targets."""
    contracts = list(
        await session.scalars(
            select(Contract)
            .join(
                Document, (Document.entity_id == Contract.id) & (Document.doc_type == CONTRACT_DOC)
            )
            .where(
                Contract.org_id == ctx.org_id,
                Contract.project_id == project_id,
                Document.status == documents.Status.APPROVED,
            )
            .order_by(Contract.number)
        )
    )
    ids = [c.id for c in contracts]
    claims: dict[uuid.UUID, list[tuple[uuid.UUID, Decimal, str]]] = {i: [] for i in ids}
    if ids:
        rows = await session.execute(
            select(Claim.contract_id, Claim.id, Claim.gross, Document.status)
            .join(Document, (Document.entity_id == Claim.id) & (Document.doc_type == CLAIM_DOC))
            .where(Claim.contract_id.in_(ids))
        )
        for contract_id, claim_id, gross, status in rows.all():
            claims[contract_id].append((claim_id, gross, status))
    extras = await extra_orders(session, ids)
    sources: list[CostSource] = []
    for contract in contracts:
        own = claims[contract.id]
        actual = sum((money(g) for _, g, st in own if st == documents.Status.APPROVED), ZERO)
        extra = total_extra_work(contract.extra_work, extras[contract.id])
        current = money(contract.amount) + extra
        keys = [(str(PaymentKind.ADVANCE), contract.id)]
        keys += [(str(PaymentKind.CLAIM), cid) for cid, _, _ in own]
        sources.append(
            CostSource(
                kind="contract", id=contract.id, number=contract.number,
                party_id=contract.party_id,
                lines=((contract.unit_id, SourceLine(current, actual)),),
                payment_keys=tuple(keys),
            )
        )  # fmt: skip
    return sources

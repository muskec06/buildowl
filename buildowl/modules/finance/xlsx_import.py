"""Import the payments sheet ("ÖDEME GİRİŞİ") of the contract tracking workbook (faz-19/04).

Runs after the contracts and claims of the same file are in. "Avans" settles the contract's
advance, "Hakediş" its claims (those of the period named in the row, else the oldest open
ones), "Diğer" stays unallocated. "Barter" rows are no cash and already deducted on the claims:
they are left out. Nothing is guessed: a row without a date needs `undated`, a row that cannot
be placed is a conflict. Reading the same file again creates nothing new."""

from __future__ import annotations

import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import PaymentKind, PaymentMethod, PaymentTarget
from buildowl.core import documents
from buildowl.core.context import ServiceContext, require
from buildowl.core.permissions import AMOUNTS_READ
from buildowl.core.providers import gather
from buildowl.core.sheets import (
    Row,
    blank,
    computed_money,
    date_cell,
    number_or_none,
    open_workbook,
    read_rows,
    text_cell,
)
from buildowl.core.text import normalize_key
from buildowl.modules.finance import service
from buildowl.modules.finance.models import Allocation, Payment
from buildowl.modules.finance.schemas import AllocationIn, PaymentCreate

PAYMENTS, CONTRACTS = "ÖDEME GİRİŞİ", "SÖZLEŞMELER"
PROJECT_TARGETS = "finance.project_targets"
METHOD_HEADER = "ÖDEME ŞEKLİ"
COLUMNS: dict[str, tuple[str, ...]] = {
    "date": ("ÖDEME TARİHİ",),
    "number": ("SIRA NO",),
    "kind": ("ÖDEME TÜRÜ",),
    "amount": ("TUTAR",),
    "period": ("İLGİLİ HAKEDİŞ DÖNEMİ",),
    "method": (METHOD_HEADER,),
    "reference": ("DEKONT / ÇEK NO",),
    "note": ("AÇIKLAMA",),
}
TOTAL_COLUMNS: dict[str, tuple[str, ...]] = {
    "number": ("SIRA NO",),
    "advance": ("AVANSTAN ÖDENEN",),
    "claim": ("HAKEDİŞ İÇİN YAPILAN ÖDEME",),
}
KINDS = {normalize_key(k): v for k, v in {
    "Avans": PaymentKind.ADVANCE, "Hakediş": PaymentKind.CLAIM, "Barter": PaymentKind.BARTER,
    "Diğer": PaymentKind.OTHER,
}.items()}  # fmt: skip
METHODS = {normalize_key(k): v for k, v in {
    "Havale/EFT": PaymentMethod.TRANSFER, "Çek": PaymentMethod.CHEQUE, "Nakit": PaymentMethod.CASH,
}.items()}  # fmt: skip
IMPORT_NOTE = "imported from Excel"

type Scope = tuple[str, uuid.UUID] | None  # kind and contract a payment settles


@dataclass
class PaymentsReport:
    created: int = 0
    existing: int = 0
    barter: int = 0
    notes: list[str] = field(default_factory=list[str])
    conflicts: list[str] = field(default_factory=list[str])
    mismatches: list[str] = field(default_factory=list[str])

    @property
    def ok(self) -> bool:
        return not self.conflicts and not self.mismatches

    def lines(self) -> list[str]:
        return [
            f"payments: +{self.created} (existing {self.existing}, barter left out {self.barter})",
            *(f"NOTE {n}" for n in self.notes),
            *(f"CONFLICT {c}" for c in self.conflicts),
            *(f"MISMATCH {m}" for m in self.mismatches),
            f"payments validation: {'OK' if self.ok else 'FAILED'}",
        ]


@dataclass
class _Entry:
    line: int
    kind: PaymentKind
    contract: PaymentTarget  # the contract's advance: carries contract and party
    paid_on: date | None
    amount: Decimal
    period: Any
    method: PaymentMethod
    reference: str | None
    description: str | None

    @property
    def scope(self) -> Scope:
        if self.kind is PaymentKind.OTHER or self.contract.contract_id is None:
            return None
        return (self.kind, self.contract.contract_id)


@dataclass
class _Stored:
    payment: Payment
    scopes: set[Scope]


def _entry(row: Row, contracts: dict[str, PaymentTarget], rep: PaymentsReport) -> _Entry | None:
    # Here a formula is a figure like any other (e.g. =100+200): Excel's result counts.
    v = {f: row.cached.get(f) if x is None else x for f, x in row.values.items()}
    where = f"{PAYMENTS} row {row.line}"
    amount = number_or_none(v["amount"])
    if amount == 0:
        return None
    if amount is None or amount < 0:
        rep.conflicts.append(f"{where}: the amount is not a positive number")
        return None
    kind = KINDS.get(normalize_key(text_cell(v.get("kind")) or ""))
    if kind is None:
        rep.conflicts.append(f"{where}: unknown payment type")
        return None
    if kind is PaymentKind.BARTER:
        rep.barter += 1
        return None
    number = text_cell(v.get("number")) or ""
    contract = contracts.get(number)
    if contract is None:
        rep.conflicts.append(f"{where}: unknown contract {number!r}")
        return None
    paid_on = date_cell(v.get("date"))
    if paid_on is None and not blank(v.get("date")):
        rep.conflicts.append(f"{where}: the payment date is not a date")
        return None
    typed = text_cell(v.get("method"))
    method = METHODS.get(normalize_key(typed)) if typed else None
    parts = [text_cell(v.get("note"))]
    if method is None:
        rep.notes.append(f"{where}: payment method {typed or 'empty'}, recorded as bank transfer")
        parts.append(f"{METHOD_HEADER}: {typed}" if typed else None)
    reference = text_cell(v.get("reference"))
    if reference is not None and len(reference) > 64:
        parts.append(reference)
        reference = None
    return _Entry(
        line=row.line, kind=kind, contract=contract, paid_on=paid_on, amount=amount,
        period=v.get("period"), method=method or PaymentMethod.TRANSFER, reference=reference,
        description="\n".join(p for p in parts if p) or None,
    )  # fmt: skip


async def _stored(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID
) -> list[_Stored]:
    """Every payment of the project, cancelled ones too: what was cancelled stays cancelled."""
    payments = {
        p.id: _Stored(p, set())
        for p in await session.scalars(
            select(Payment)
            .where(Payment.org_id == ctx.org_id, Payment.project_id == project_id)
            .order_by(Payment.created_at, Payment.id)
        )
    }
    for a in await session.scalars(select(Allocation).where(Allocation.payment_id.in_(payments))):
        payments[a.payment_id].scopes.add((a.kind, a.contract_id) if a.contract_id else None)
    return list(payments.values())


def _take(pool: list[_Stored], e: _Entry) -> bool:
    """Remove the stored payment this row became earlier; a row without a date fits any date."""
    for i, s in enumerate(pool):
        p = s.payment
        if (
            (p.party_id, p.amount, p.reference) == (e.contract.party_id, e.amount, e.reference)
            and (e.paid_on is None or p.payment_date == e.paid_on)
            and s.scopes == ({e.scope} if e.scope else set[Scope]())
        ):
            del pool[i]
            return True
    return False


def _claims_of(e: _Entry, claims: list[PaymentTarget]) -> list[PaymentTarget]:
    """The contract's claims this row may settle, oldest first."""
    own = [c for c in claims if c.contract_id == e.contract.contract_id]
    if blank(e.period):
        return own
    month = date_cell(e.period)
    if month is not None:
        return [
            c
            for c in own
            if c.period_end and (c.period_end.year, c.period_end.month) == (month.year, month.month)
        ]
    name = normalize_key(text_cell(e.period) or "")
    return [c for c in own if c.claim_no and normalize_key(c.claim_no) == name]


def _spread(amount: Decimal, claims: list[PaymentTarget], opened: dict[uuid.UUID, Decimal]
) -> list[AllocationIn]:  # fmt: skip
    """Oldest debt first; what exceeds all of it goes to the last claim (shown as overpaid)."""
    parts: dict[uuid.UUID, Decimal] = {}
    left = amount
    for c in claims:
        part = min(left, max(opened[c.id], Decimal(0)))
        if part > 0:
            parts[c.id] = part
            left -= part
    if left > 0:
        parts[claims[-1].id] = parts.get(claims[-1].id, Decimal(0)) + left
    for claim_id, part in parts.items():
        opened[claim_id] -= part
    return [AllocationIn(kind="claim", target_id=i, amount=p) for i, p in parts.items()]


async def import_payments(
    session: AsyncSession,
    ctx: ServiceContext,
    path: Path,
    project_id: uuid.UUID,
    undated: date | None = None,
    approve: bool = False,
) -> PaymentsReport:
    """Import and validate; the caller commits. `undated`: date of rows without one.
    `approve`: record the new payments as approved history (D-070)."""
    require(ctx, service.WRITE, project_id)
    require(ctx, AMOUNTS_READ, project_id)
    rep = PaymentsReport()
    written, computed = open_workbook(path)
    if PAYMENTS not in written.sheetnames:
        return rep
    rows = read_rows(written[PAYMENTS], computed[PAYMENTS], PAYMENTS, COLUMNS, "amount")

    found: list[PaymentTarget] = [
        t for answer in await gather(session, ctx, PROJECT_TARGETS, project_id=project_id)
        for t in answer
    ]  # fmt: skip
    contracts = {t.contract_no: t for t in found if t.kind is PaymentKind.ADVANCE}
    claims = [t for t in found if t.kind is PaymentKind.CLAIM]
    opened = {c.id: c.due for c in claims}
    for a in await session.scalars(
        service.live_allocations(
            Payment.project_id == project_id, Allocation.kind == PaymentKind.CLAIM
        )
    ):
        if a.target_id in opened:
            opened[a.target_id] -= a.amount

    entries = [e for e in (_entry(r, contracts, rep) for r in rows) if e is not None]
    pool = await _stored(session, ctx, project_id)
    fresh: list[_Entry] = []
    # Rows with a date first: one without must not take their payment.
    for e in sorted(entries, key=lambda e: e.paid_on is None):
        if _take(pool, e):
            rep.existing += 1
        else:
            fresh.append(e)

    for e in sorted(fresh, key=lambda e: (e.paid_on or undated or date.max, e.line)):
        where = f"{PAYMENTS} row {e.line}"
        paid_on = e.paid_on or undated
        if paid_on is None:
            rep.conflicts.append(f"{where}: no payment date (type it, or use --undated-payments)")
            continue
        if e.paid_on is None:
            rep.notes.append(f"{where}: no payment date, recorded as {paid_on.isoformat()}")
        allocations: list[AllocationIn] = []
        if e.kind is PaymentKind.ADVANCE:
            allocations = [AllocationIn(kind="advance", target_id=e.contract.id, amount=e.amount)]
        elif e.kind is PaymentKind.CLAIM:
            fit = _claims_of(e, claims)
            if not fit:
                rep.conflicts.append(f"{where}: no claim of this contract and period to settle")
                continue
            allocations = _spread(e.amount, fit, opened)
        payment = await service.create_payment(
            session,
            ctx,
            PaymentCreate(
                project_id=project_id, party_id=e.contract.party_id, payment_date=paid_on,
                amount=e.amount, method=e.method, reference=e.reference,
                description=e.description, allocations=allocations,
            ),
        )  # fmt: skip
        rep.created += 1
        if approve:
            doc = await documents.get_document(session, ctx, service.PAYMENT_DOC, payment.id)
            await documents.import_approved(session, ctx, doc, IMPORT_NOTE)

    await _validate(session, written, computed, project_id, contracts, rep)
    return rep


async def _validate(
    session: AsyncSession, written: Any, computed: Any, project_id: uuid.UUID,
    contracts: dict[str, PaymentTarget], rep: PaymentsReport,
) -> None:  # fmt: skip
    """Paid advance and claim payments per contract: Excel's own totals against ours."""
    if CONTRACTS not in written.sheetnames:
        return
    paid: dict[tuple[str, uuid.UUID | None], Decimal] = defaultdict(Decimal)
    for a in await session.scalars(service.live_allocations(Payment.project_id == project_id)):
        paid[(a.kind, a.contract_id)] += a.amount
    for row in read_rows(
        written[CONTRACTS], computed[CONTRACTS], CONTRACTS, TOTAL_COLUMNS, "number"
    ):
        contract = contracts.get(text_cell(row.values["number"]) or "")
        if contract is None:
            continue
        for kind in ("advance", "claim"):
            expected = computed_money(row.cached.get(kind))
            actual = paid[(kind, contract.contract_id)]
            if expected is not None and expected != actual:
                rep.mismatches.append(
                    f"{CONTRACTS} row {row.line}: paid {kind} Excel {expected}, database {actual}"
                )

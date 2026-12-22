"""Payments of the tracking workbook (faz-19/04): a fictional file, and only totals of the
example one."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import openpyxl
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import ServiceContext
from buildowl.core.models import Document, Project
from buildowl.core.modules import load_modules
from buildowl.core.permissions import AMOUNTS_READ
from buildowl.core.seed import seed
from buildowl.modules.contract import service as contracts
from buildowl.modules.contract.models import Contract
from buildowl.modules.contract.xlsx_import import import_workbook
from buildowl.modules.finance.models import Allocation, Payment
from buildowl.modules.finance.xlsx_import import PaymentsReport, import_payments

pytestmark = pytest.mark.db

D = Decimal
TODAY = date(2026, 12, 9)
V2 = Path(__file__).resolve().parents[2] / "examples" / "Sozlesme_Takip_Listesi_v2.xlsx"
type Env = tuple[ServiceContext, Project]

PAYMENT_HEADERS = (
    "ÖDEME TARİHİ", "SIRA NO", "BİRİM", "FİRMA", "ÖDEME TÜRÜ", "TUTAR", "İLGİLİ HAKEDİŞ DÖNEMİ",
    "ÖDEME ŞEKLİ", "DEKONT / ÇEK NO", "AÇIKLAMA",
)  # fmt: skip
JAN, FEB = date(2026, 1, 31), date(2026, 2, 28)


def pay(
    on: Any, number: Any, kind: str, amount: Any, period: Any = None, method: Any = "Havale/EFT",
    reference: Any = None, note: Any = None,
) -> tuple[Any, ...]:  # fmt: skip
    return (on, number, None, None, kind, amount, period, method, reference, note)


ROWS = (
    pay(date(2026, 1, 5), 1, "Avans", 1000, reference="D-1"),
    pay(date(2026, 2, 10), 1, "Hakediş", 100, period=JAN, method="Çek", reference=4521),
    pay(date(2026, 3, 10), 1, "Hakediş", 2000, method="Senet", note="kısmi"),
    pay(date(2026, 3, 11), 1, "Barter", 300),
    pay(date(2026, 3, 12), 2, "Diğer", 50.25, method="Nakit"),
)


def workbook(
    path: Path, rows: Sequence[tuple[Any, ...]] = ROWS, advance: Any = 1000, claim: Any = 2100
) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "SÖZLEŞMELER"
    ws.append((
        "SIRA NO", "BİRİMİ", "YÜKLENİCİ / SATICI FİRMA", "SÖZLEŞME BEDELİ (KDV HARİÇ)",
        "SÖZLEŞME AVANSI", "AVANSTAN ÖDENEN", "HAKEDİŞ İÇİN YAPILAN ÖDEME",
    ))  # fmt: skip
    ws.append((1, "İNŞAAT", "Örnek Yapı", 100000, 1000, advance, claim))
    ws.append((2, "MEKANİK", "Örnek Tesisat", 50000, 0, 0, 0))
    ws = wb.create_sheet("HAKEDİŞ")
    ws.append((
        "SIRA NO", "HAKEDİŞ DÖNEMİ (AY SONU)", "HAKEDİŞ NO", "BRÜT HAKEDİŞ (KDV HARİÇ)",
    ))  # fmt: skip
    ws.append((1, JAN, "1", 1000))
    ws.append((1, FEB, "2", 1000))
    ws = wb.create_sheet("ÖDEME GİRİŞİ")
    ws.append(PAYMENT_HEADERS)
    for row in rows:
        ws.append(row)
    wb.save(path)
    return path


@pytest.fixture
async def env(session: AsyncSession) -> Env:
    reg = load_modules()
    result = await seed(session)
    names = {p.name for m in ("contract", "finance") for p in reg.get(m).permissions}
    ctx = ServiceContext(org_id=result.org.id, org_permissions=frozenset(names) | {AMOUNTS_READ})
    return ctx, result.project


async def load(session: AsyncSession, env: Env, path: Path, **kwargs: Any) -> PaymentsReport:
    ctx, project = env
    first = await import_workbook(session, ctx, path, project.id, TODAY)
    assert first.ok, first.lines()
    return await import_payments(session, ctx, path, project.id, **kwargs)


async def by_amount(session: AsyncSession) -> dict[Decimal, tuple[Payment, dict[str, Decimal]]]:
    found: dict[Decimal, tuple[Payment, dict[str, Decimal]]] = {}
    for p in await session.scalars(select(Payment)):
        rows = await session.scalars(select(Allocation).where(Allocation.payment_id == p.id))
        found[p.amount] = (p, {f"{a.kind}:{a.target_id}": a.amount for a in rows})
    return found


async def test_payments_settle_advance_and_claims(
    session: AsyncSession, env: Env, tmp_path: Path
) -> None:
    ctx, project = env
    path = workbook(tmp_path / "a.xlsx")
    rep = await load(session, env, path, approve=True)
    assert rep.ok, rep.lines()
    assert (rep.created, rep.existing, rep.barter) == (4, 0, 1)
    assert any("Senet" in n for n in rep.notes)

    contract = await session.scalar(select(Contract).where(Contract.number == "1"))
    assert contract is not None
    jan, feb = sorted(
        await contracts.list_claims(session, ctx, contract.id), key=lambda c: c.period_end
    )
    paid = await by_amount(session)
    assert paid[D("1000.00")][1] == {f"advance:{contract.id}": D("1000.00")}
    cheque, parts = paid[D("100.00")]
    assert (cheque.method, cheque.reference) == ("cheque", "4521")
    assert parts == {f"claim:{jan.id}": D("100.00")}
    # No period: the oldest open debt first, the rest on the next claim.
    note, parts = paid[D("2000.00")]
    left = jan.payable - D(100)
    assert parts == {f"claim:{jan.id}": left, f"claim:{feb.id}": D(2000) - left}
    assert (note.method, note.description) == ("transfer", "kısmi\nÖDEME ŞEKLİ: Senet")
    other, parts = paid[D("50.25")]
    assert (other.method, parts) == ("cash", {})

    out = await contracts.contract_summary(session, ctx, contract.id, TODAY)
    assert (out.advance_paid, out.claim_payments) == (D("1000.00"), D("2100.00"))
    statuses = await session.scalars(
        select(Document.status).where(Document.doc_type == "finance.payment")
    )
    assert set(statuses) == {"approved"}

    again = await import_payments(session, ctx, path, project.id, approve=True)
    assert again.ok, again.lines()
    assert (again.created, again.existing) == (0, 4)


async def test_equal_rows_are_separate_payments(
    session: AsyncSession, env: Env, tmp_path: Path
) -> None:
    twice = (pay(date(2026, 1, 5), 1, "Avans", 400), pay(date(2026, 1, 5), 1, "Avans", 400))
    rep = await load(session, env, workbook(tmp_path / "a.xlsx", twice[:1], 400, 0))
    assert (rep.ok, rep.created) == (True, 1)
    rep = await load(session, env, workbook(tmp_path / "b.xlsx", twice, 800, 0))
    assert (rep.ok, rep.created, rep.existing) == (True, 1, 1)


async def test_a_missing_date_is_never_invented(
    session: AsyncSession, env: Env, tmp_path: Path
) -> None:
    path = workbook(tmp_path / "a.xlsx", (pay(None, 1, "Avans", 1000),), 1000, 0)
    rep = await load(session, env, path)
    assert (rep.ok, rep.created) == (False, 0)
    assert any("no payment date" in c for c in rep.conflicts)

    rep = await load(session, env, path, undated=date(2026, 1, 1))
    assert (rep.ok, rep.created) == (True, 1)
    # Another date on the next run still finds the payment.
    rep = await load(session, env, path, undated=date(2026, 6, 1))
    assert (rep.ok, rep.created, rep.existing) == (True, 0, 1)


@pytest.mark.parametrize(
    ("row", "text"),
    [
        (pay(JAN, 9, "Avans", 10), "unknown contract"),
        (pay(JAN, 1, "Bağış", 10), "unknown payment type"),
        (pay(JAN, 1, "Avans", -10), "not a positive number"),
        (pay(JAN, 1, "Avans", "on lira"), "not a positive number"),
        (pay("dün", 1, "Avans", 10), "not a date"),
        (pay(JAN, 1, "Hakediş", 10, period=date(2025, 5, 31)), "no claim"),
        (pay(JAN, 2, "Hakediş", 10), "no claim"),
    ],
)
async def test_rows_that_cannot_be_placed(
    session: AsyncSession, env: Env, tmp_path: Path, row: tuple[Any, ...], text: str
) -> None:
    rep = await load(session, env, workbook(tmp_path / "a.xlsx", (row,), 0, 0))
    assert rep.created == 0
    assert [text in c for c in rep.conflicts] == [True]


async def test_excel_totals_are_compared(session: AsyncSession, env: Env, tmp_path: Path) -> None:
    rep = await load(session, env, workbook(tmp_path / "a.xlsx", ROWS, 1000, 2100.5))
    assert not rep.conflicts
    assert [("paid claim" in m) for m in rep.mismatches] == [True]


async def test_example_workbook(session: AsyncSession, env: Env) -> None:
    """The totals only; the file's rows stay out of the tests."""
    ctx, _ = env
    rep = await load(session, env, V2, undated=TODAY, approve=True)
    assert rep.ok, "example payments differ from Excel"
    total = await session.scalar(select(func.sum(Payment.amount)))
    advance = D(0)
    for c in await session.scalars(select(Contract.id)):
        advance += (await contracts.contract_summary(session, ctx, c, TODAY)).advance_paid
    assert advance == total

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import openpyxl
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import ServiceContext
from buildowl.core.models import Document, Parameter, Project
from buildowl.core.modules import load_modules
from buildowl.core.permissions import AMOUNTS_READ
from buildowl.core.seed import seed
from buildowl.core.text import normalize_key, tr_upper
from buildowl.modules.contract import service
from buildowl.modules.contract.models import Claim, Contract
from buildowl.modules.contract.xlsx_import import import_workbook, read_workbook

EXAMPLES = Path(__file__).resolve().parents[4] / "examples"
SIMPLE = EXAMPLES / "Sozlesme_Takip_Basit_Ornek_Veri.xlsx"
V2 = EXAMPLES / "Sozlesme_Takip_Listesi_v2.xlsx"
TODAY = date(2026, 12, 9)
D = Decimal


@pytest.fixture
async def env(session: AsyncSession) -> tuple[ServiceContext, Project]:
    reg = load_modules()
    result = await seed(session)
    perms = frozenset(p.name for p in reg.get("contract").permissions) | {AMOUNTS_READ}
    return ServiceContext(org_id=result.org.id, org_permissions=perms), result.project


async def _count(session: AsyncSession, model: Any, project_id: uuid.UUID) -> int:
    return (
        await session.scalar(
            select(func.count()).select_from(model).where(model.project_id == project_id)
        )
        or 0
    )


def test_tr_upper() -> None:
    assert tr_upper("Mekanik") == "MEKANİK"
    assert tr_upper("ısı") == "ISI"
    assert normalize_key("  Elektrik  işleri ") == "ELEKTRİK İŞLERİ"


@pytest.mark.db
async def test_simple_workbook_imports_and_reimports(
    session: AsyncSession, env: tuple[ServiceContext, Project]
) -> None:
    ctx, project = env
    first = await import_workbook(session, ctx, SIMPLE, project.id, TODAY)
    assert first.lines()[-1] == "validation: OK", first.lines()
    assert (first.contracts_created, first.claims_created) == (8, 50)
    assert first.units_created == 0  # İNŞAAT/MEKANİK/ELEKTRİK match seeded units

    second = await import_workbook(session, ctx, SIMPLE, project.id, TODAY)
    assert second.ok
    assert (second.contracts_created, second.claims_created) == (0, 0)
    assert (second.contracts_existing, second.claims_existing) == (8, 50)
    assert await _count(session, Contract, project.id) == 8
    assert await _count(session, Claim, project.id) == 50

    withholding = await session.scalar(
        select(Contract.withholding_rate).where(Contract.withholding_rate.is_not(None))
    )
    assert withholding is not None  # literal rate cell became a contract override


@pytest.mark.db
async def test_v2_import_matches_golden_totals(
    session: AsyncSession, env: tuple[ServiceContext, Project]
) -> None:
    ctx, project = env
    report = await import_workbook(session, ctx, V2, project.id, TODAY)
    assert report.ok, report.lines()
    contracts = (
        await session.scalars(select(Contract).where(Contract.project_id == project.id))
    ).all()
    totals = {"amount": sum((c.amount for c in contracts), D(0))}
    fields = ("total_gross", "total_retention", "total_overhead", "total_stamp",
              "remaining_barter", "total_payable")  # fmt: skip
    for f in fields:
        totals[f] = D(0)
    for c in contracts:
        out = await service.contract_summary(session, ctx, c.id, TODAY)
        for f in fields:
            totals[f] += getattr(out, f)
    assert totals == {
        "amount": D("141829452.00"),
        "total_gross": D("54720227.30"),
        "total_retention": D("2739983.15"),
        "total_overhead": D("273601.13"),
        "total_stamp": D("518747.75"),
        "remaining_barter": D("42293723.02"),
        "total_payable": D("48733132.59"),
    }


@pytest.mark.db
async def test_dry_run_leaves_nothing(
    session: AsyncSession, env: tuple[ServiceContext, Project]
) -> None:
    ctx, project = env
    params_before = await session.scalar(select(func.count()).select_from(Parameter))
    savepoint = await session.begin_nested()
    report = await import_workbook(session, ctx, SIMPLE, project.id, TODAY, approve=True)
    statuses = await session.scalars(
        select(Document.status).where(Document.project_id == project.id)
    )
    assert set(statuses) == {"approved"}  # historical records, no workflow (D-070)
    await savepoint.rollback()
    assert report.ok and report.contracts_created == 8
    assert await _count(session, Contract, project.id) == 0
    assert await session.scalar(select(func.count()).select_from(Parameter)) == params_before


def _synthetic(path: Path, *, payable: float, amount: int = 1000) -> Path:
    """A minimal workbook with columns in a different order and header on row 2."""
    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "SÖZLEŞMELER"
    ws.append(["başlık"])
    ws.append(["SÖZLEŞME BEDELİ (KDV HARİÇ)", "Yüklenici / Satıcı Firma", "Sıra No", "Birimi",
               "Sözleşme Bitiş Tarihi"])  # fmt: skip
    ws.append([amount, "Deneme Ltd.", "K1", "Peyzaj", date(2027, 1, 31)])
    claims = wb.create_sheet("HAKEDİŞ")
    claims.append(["BRÜT HAKEDİŞ (KDV HARİÇ)", "SIRA NO", "HAKEDİŞ DÖNEMİ (AY SONU)",
                   "HAKEDİŞ NO", "ÖDENECEK TUTAR (KDV DAHİL)"])  # fmt: skip
    claims.append([100, "K1", date(2026, 11, 30), 1, payable])
    claims.append([None, None, None, None, None])
    out = path / "synthetic.xlsx"
    wb.save(out)
    return out


def test_header_mapping_is_position_independent(tmp_path: Path) -> None:
    book = read_workbook(_synthetic(tmp_path, payable=1.0))
    assert [r.values["number"] for r in book.contracts] == ["K1"]
    assert book.contracts[0].values["amount"] == 1000
    assert [r.values["gross"] for r in book.claims] == [100]
    assert book.summary == [] and book.params == {}


@pytest.mark.db
async def test_mismatch_and_conflict_reported(
    session: AsyncSession, env: tuple[ServiceContext, Project], tmp_path: Path
) -> None:
    ctx, project = env
    # 100 gross, default rates: 5 + 0.5 + 0.95 (stamp) = 6.45 deductions; net 93.55 + vat 20
    good = await import_workbook(
        session, ctx, _synthetic(tmp_path, payable=113.55), project.id, TODAY
    )
    assert good.ok, good.lines()
    assert good.units_created == 1  # "Peyzaj" is not a seeded unit
    bad = await import_workbook(
        session, ctx, _synthetic(tmp_path, payable=999.99, amount=2000), project.id, TODAY
    )
    assert not bad.ok
    assert any("amount" in c and "not changed" in c for c in bad.conflicts)
    assert any("payable Excel 999.99" in m for m in bad.mismatches)
    amount = await session.scalar(select(Contract.amount).where(Contract.number == "K1"))
    assert amount == D("1000.00")

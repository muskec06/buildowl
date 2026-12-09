from __future__ import annotations

from datetime import date
from io import BytesIO
from pathlib import Path
from typing import Any

import openpyxl
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.core.context import ServiceContext
from buildowl.core.models import Project
from buildowl.core.modules import load_modules
from buildowl.core.permissions import AMOUNTS_READ
from buildowl.core.seed import seed
from buildowl.modules.contract import summary
from buildowl.modules.contract.xlsx_export import build_report
from buildowl.modules.contract.xlsx_import import (
    CLAIMS,
    CONTRACTS,
    PARAMS,
    SUMMARY,
    TOTAL_ROW,
    import_workbook,
    read_workbook,
)
from tests.db.fixtures import login

EXAMPLES = Path(__file__).resolve().parents[4] / "examples"
SIMPLE = EXAMPLES / "Sozlesme_Takip_Basit_Ornek_Veri.xlsx"
V2 = EXAMPLES / "Sozlesme_Takip_Listesi_v2.xlsx"
TODAY = date(2026, 12, 9)

pytestmark = pytest.mark.db


@pytest.fixture
async def env(session: AsyncSession) -> tuple[ServiceContext, Project]:
    reg = load_modules()
    result = await seed(session)
    perms = frozenset(p.name for p in reg.get("contract").permissions) | {AMOUNTS_READ}
    return ServiceContext(org_id=result.org.id, org_permissions=perms), result.project


async def _round_trip(
    session: AsyncSession, ctx: ServiceContext, project: Project, source: Path, tmp_path: Path
) -> None:
    first = await import_workbook(session, ctx, source, project.id, TODAY, approve=True)
    assert first.ok, first.lines()

    name, data = await build_report(session, ctx, project.id, "approved", TODAY)
    assert name == f"takip-listesi-{project.code}-2026-12-09.xlsx"
    exported = tmp_path / name
    exported.write_bytes(data)

    copy = Project(org_id=project.org_id, code="KOPYA", name="Kopya proje")
    session.add(copy)
    await session.flush()
    again = await import_workbook(session, ctx, exported, copy.id, TODAY)
    assert again.ok, again.lines()  # every cached figure of the export matches the database
    assert (again.contracts_created, again.claims_created) == (
        first.contracts_created,
        first.claims_created,
    )
    book = read_workbook(exported)
    assert len(book.summary) >= 1  # unit rows were validated too

    # the copy (all drafts) computes the same project totals
    a = await summary.project_summary(
        session, ctx, summary.SummaryQuery(project_id=project.id, today=TODAY)
    )
    b = await summary.project_summary(
        session, ctx, summary.SummaryQuery(project_id=copy.id, basis="all", today=TODAY)
    )
    assert a.totals == b.totals


async def test_export_imports_back_with_validation_ok(
    session: AsyncSession, env: tuple[ServiceContext, Project], tmp_path: Path
) -> None:
    ctx, project = env
    await _round_trip(session, ctx, project, SIMPLE, tmp_path)


@pytest.mark.slow
async def test_v2_export_round_trip(
    session: AsyncSession, env: tuple[ServiceContext, Project], tmp_path: Path
) -> None:
    ctx, project = env
    await _round_trip(session, ctx, project, V2, tmp_path)


async def test_layout_values_and_totals(
    session: AsyncSession, env: tuple[ServiceContext, Project]
) -> None:
    ctx, project = env
    await import_workbook(session, ctx, SIMPLE, project.id, TODAY, approve=True)
    _, data = await build_report(session, ctx, project.id, "approved", TODAY)
    wb = openpyxl.load_workbook(BytesIO(data))
    assert wb.sheetnames == [SUMMARY, CONTRACTS, CLAIMS, PARAMS]

    ws = wb[CONTRACTS]
    assert ws.cell(4, 2).value == "SIRA NO"
    assert all(not str(c.value).startswith("=") for row in ws.iter_rows() for c in row if c.value)
    total = next(r for r in range(5, ws.max_row + 1) if ws.cell(r, 4).value == TOTAL_ROW)
    expected = await summary.project_summary(
        session, ctx, summary.SummaryQuery(project_id=project.id, today=TODAY)
    )
    headers = {ws.cell(4, c).value: c for c in range(2, ws.max_column + 1)}
    gross = ws.cell(total, headers["TOPLAM HAKEDİŞ (KDV HARİÇ)"]).value
    assert f"{gross:.2f}" == str(expected.totals.total_gross)
    assert ws.cell(total, headers["SÖZLEŞME BEDELİ (KDV HARİÇ)"]).value is None

    ozet = wb[SUMMARY]
    last = max(r for r in range(6, ozet.max_row + 1) if ozet.cell(r, 2).value == TOTAL_ROW)
    assert f"{ozet.cell(last, 14).value:.2f}" == str(expected.totals.total_payable)


async def test_amount_columns_dropped_without_permission(
    session: AsyncSession, env: tuple[ServiceContext, Project]
) -> None:
    ctx, project = env
    await import_workbook(session, ctx, SIMPLE, project.id, TODAY, approve=True)
    blind = ServiceContext(org_id=ctx.org_id, org_permissions=ctx.org_permissions - {AMOUNTS_READ})
    _, data = await build_report(session, blind, project.id, "approved", TODAY)
    wb = openpyxl.load_workbook(BytesIO(data))
    headers = [c.value for c in wb[CONTRACTS][4] if c.value]
    assert "SIRA NO" in headers and "GERÇEKLEŞME %" in headers
    assert "GÜNCEL SÖZLEŞME BEDELİ" not in headers
    assert "BRÜT HAKEDİŞ (KDV HARİÇ)" not in [c.value for c in wb[CLAIMS][4]]


async def test_report_endpoint(api: AsyncClient, actors: dict[str, Any]) -> None:
    await login(api, "admin@example.com")
    project = actors["project"]
    res = await api.get(
        "/api/v1/contract/report.xlsx", params={"project_id": str(project.id), "basis": "all"}
    )
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert "attachment" in res.headers["content-disposition"]
    assert openpyxl.load_workbook(BytesIO(res.content)).sheetnames[0] == SUMMARY

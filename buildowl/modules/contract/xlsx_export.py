"""Project data as the legacy "Sözleşme ve Hakediş Takip Listesi" workbook (D-098).

Same sheet names, header texts and column order as the workbook `xlsx_import` reads, so an
export imports back with validation OK. Every figure is a value (no formulas) from calc; total
rows come from `total_summaries`. Without `core.amounts.read` the money columns are left out.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import (
    ClaimRates,
    ContractSummary,
    SummaryTotals,
    advance_rate,
    total_summaries,
)
from buildowl.core.context import ServiceContext
from buildowl.core.list_export import names
from buildowl.core.models import CostCode, Party, Project
from buildowl.core.parameters import get_decimal_parameters
from buildowl.core.permissions import AMOUNTS_READ
from buildowl.modules.contract import summary
from buildowl.modules.contract.models import Claim, Contract
from buildowl.modules.contract.xlsx_import import (
    CLAIMS,
    CONTRACTS,
    PARAM_LABELS,
    PARAMS,
    SUMMARY,
    TOTAL_ROW,
)

TITLE = "SÖZLEŞME VE HAKEDİŞ TAKİP LİSTESİ"
BASIS_TEXT = {"approved": "Onaylı", "submitted": "Onayda olanlar dahil", "all": "Tümü"}
DURATION_TEXT = {"ongoing": "DEVAM EDİYOR", "completed": "TAMAMLANDI", "overdue": "SÜRESİ DOLDU"}
MONEY, PERCENT, RATE, DATE, TEXT, COUNT = "money", "percent", "rate", "date", "text", "count"
FORMATS = {
    MONEY: "#,##0.00",
    PERCENT: "0.00%",
    RATE: "0.000%",
    DATE: "DD.MM.YYYY",
    COUNT: "0",
}
FIRST_COL = 2  # column B, as in the legacy workbook
HEAD_FILL = PatternFill("solid", fgColor="DDE4EE")
TOTAL_FILL = PatternFill("solid", fgColor="F1F3F6")
THIN = Side(style="thin", color="B8C0CC")


@dataclass(frozen=True, slots=True)
class Col:
    header: str
    kind: str
    value: Callable[[Any], Any]
    width: int = 16
    in_total: bool = False  # filled on the SÖZLEŞMELER total row (a summed calc field)


@dataclass(frozen=True, slots=True)
class _ContractRow:
    contract: Contract
    unit: str
    party: str
    summary: ContractSummary
    advance_rate: Decimal


@dataclass(frozen=True, slots=True)
class _ClaimRow:
    claim: Claim
    contract: Contract
    unit: str
    party: str


def _s(field: str) -> Callable[[Any], Any]:
    return lambda r: getattr(r.summary, field)


def _sum_col(header: str, kind: str, field: str, width: int = 16) -> Col:
    return Col(header, kind, _s(field), width, in_total=True)


def _c(field: str) -> Callable[[Any], Any]:
    return lambda r: getattr(r.contract, field)


def _k(field: str) -> Callable[[Any], Any]:
    return lambda r: getattr(r.claim, field)


def _duration(r: _ContractRow) -> str | None:
    status = r.summary.duration_status
    return DURATION_TEXT[status.value] if status is not None else None


CONTRACT_COLS: tuple[Col, ...] = (
    Col("SIRA NO", TEXT, _c("number"), 12),
    Col("BİRİMİ", TEXT, lambda r: r.unit, 22),
    Col("YÜKLENİCİ / SATICI FİRMA", TEXT, lambda r: r.party, 32),
    Col("SÖZLEŞME TARİHİ", DATE, _c("contract_date"), 13),
    Col("YER TESLİM TARİHİ", DATE, _c("site_handover_date"), 13),
    Col("SÖZLEŞME BİTİŞ TARİHİ", DATE, _c("end_date"), 13),
    Col("SÖZLEŞME BEDELİ (KDV HARİÇ)", MONEY, _c("amount")),
    Col("EK İŞ / BEDEL ARTIŞI", MONEY, _c("extra_work")),
    _sum_col("GÜNCEL SÖZLEŞME BEDELİ", MONEY, "current_amount"),
    Col("SÖZLEŞME AVANSI", MONEY, _c("advance")),
    _sum_col("AVANSTAN ÖDENEN", MONEY, "advance_paid"),
    Col("BARTER BEDELİ", MONEY, _c("barter_amount")),
    _sum_col("BARTER KESİLEN", MONEY, "barter_deducted"),
    _sum_col("TOPLAM HAKEDİŞ (KDV HARİÇ)", MONEY, "total_gross"),
    _sum_col("SÖZLEŞMEDEN KALAN", MONEY, "remaining"),
    _sum_col("TEMİNAT TOPLAMI", MONEY, "total_retention"),
    _sum_col("GENEL GİDER KESİNTİSİ", MONEY, "total_overhead"),
    _sum_col("DİĞER KESİNTİLER (DAMGA DAHİL)", MONEY, "other_deductions"),
    _sum_col("AVANS MAHSUP EDİLEN", MONEY, "advance_offset"),
    _sum_col("KALAN AVANS (ÖDENEN-MAHSUP)", MONEY, "remaining_advance"),
    _sum_col("KALAN BARTER", MONEY, "remaining_barter"),
    _sum_col("TOPLAM NET ÖDENECEK (KDV DAHİL)", MONEY, "total_payable"),
    _sum_col("HAKEDİŞ İÇİN YAPILAN ÖDEME", MONEY, "claim_payments"),
    _sum_col("HAKEDİŞTEN KALAN BORÇ", MONEY, "remaining_debt"),
    _sum_col("GERÇEKLEŞME %", PERCENT, "completion", 12),
    Col("SÜRE DURUMU", TEXT, _duration, 15),
    Col("SÖZLEŞME ÖZEL ŞARTLARI", TEXT, _c("special_terms"), 30),
    # blank = the project rate (PARAMETRELER); a value = this contract's own rate
    Col("TEMİNAT %", RATE, _c("retention_rate"), 11),
    Col("GENEL GİDER %", RATE, _c("overhead_rate"), 11),
    Col("AVANS MAHSUP %", RATE, lambda r: r.advance_rate, 11),
    Col("KDV %", RATE, _c("vat_rate"), 11),
    Col("TEVKİFAT %", RATE, _c("withholding_rate"), 11),
    Col("DAMGA VERGİSİ %", RATE, _c("stamp_rate"), 11),
)

CLAIM_COLS: tuple[Col, ...] = (
    Col("SIRA NO", TEXT, lambda r: r.contract.number, 12),
    Col("BİRİM", TEXT, lambda r: r.unit, 22),
    Col("FİRMA", TEXT, lambda r: r.party, 32),
    Col("HAKEDİŞ DÖNEMİ (AY SONU)", DATE, _k("period_end"), 13),
    Col("HAKEDİŞ NO", TEXT, _k("claim_no"), 10),
    Col("BRÜT HAKEDİŞ (KDV HARİÇ)", MONEY, _k("gross")),
    Col("TEMİNAT", MONEY, _k("retention")),
    Col("GENEL GİDER", MONEY, _k("overhead")),
    Col("AVANS MAHSUBU", MONEY, _k("advance_offset")),
    Col("BARTER KESİNTİSİ", MONEY, _k("barter")),
    Col("DAMGA VERGİSİ", MONEY, _k("stamp")),
    Col("DİĞER KESİNTİ", MONEY, _k("other")),
    Col("DİĞER KESİNTİ AÇIKLAMASI", TEXT, _k("other_note"), 24),
    Col("TOPLAM KESİNTİ", MONEY, _k("total_deductions")),
    Col("NET HAKEDİŞ", MONEY, _k("net")),
    Col("KDV", MONEY, _k("vat")),
    Col("KDV TEVKİFATI", MONEY, _k("withholding")),
    Col("ÖDENECEK TUTAR (KDV DAHİL)", MONEY, _k("payable")),
    Col("AÇIKLAMA", TEXT, _k("note"), 30),
)


def _t(field: str) -> Callable[[Any], Any]:
    return lambda r: getattr(r[1], field)


SUMMARY_COLS: tuple[Col, ...] = (
    Col("BİRİM", TEXT, lambda r: r[0], 26),
    Col("GÜNCEL SÖZLEŞME BEDELİ", MONEY, _t("current_amount")),
    Col("TOPLAM HAKEDİŞ (BRÜT)", MONEY, _t("total_gross")),
    Col("SÖZLEŞMEDEN KALAN", MONEY, _t("remaining")),
    Col("% GERÇEKLEŞME", PERCENT, _t("completion"), 12),
    Col("TEMİNAT", MONEY, _t("total_retention")),
    Col("GENEL GİDER", MONEY, _t("total_overhead")),
    Col("DİĞER KESİNTİLER", MONEY, _t("other_deductions")),
    Col("AVANS ÖDENEN", MONEY, _t("advance_paid")),
    Col("AVANS MAHSUP", MONEY, _t("advance_offset")),
    Col("KALAN AVANS", MONEY, _t("remaining_advance")),
    Col("KALAN BARTER", MONEY, _t("remaining_barter")),
    Col("TOPLAM NET ÖDENECEK", MONEY, _t("total_payable")),
    Col("HAKEDİŞ ÖDEMESİ", MONEY, _t("claim_payments")),
    Col("HAKEDİŞTEN KALAN BORÇ", MONEY, _t("remaining_debt")),
)


def _visible(cols: Sequence[Col], amounts: bool) -> list[Col]:
    return [c for c in cols if amounts or c.kind != MONEY]


def _sheet(
    wb: Workbook,
    name: str,
    title: str,
    cols: Sequence[Col],
    rows: Sequence[Any],
    header_row: int,
    total: Any = None,
) -> Worksheet:
    ws = wb.create_sheet(name)
    ws.cell(1, FIRST_COL, title).font = Font(bold=True, size=13)
    for i, col in enumerate(cols):
        c = FIRST_COL + i
        cell = ws.cell(header_row, c, col.header)
        cell.font = Font(bold=True)
        cell.fill = HEAD_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        cell.border = Border(top=THIN, bottom=THIN, left=THIN, right=THIN)
        ws.column_dimensions[get_column_letter(c)].width = col.width
    ws.row_dimensions[header_row].height = 42
    ws.freeze_panes = ws.cell(header_row + 1, FIRST_COL)
    line = header_row
    for row in rows:
        line += 1
        _write_row(ws, line, cols, row)
    if total is not None:
        line += 1
        if isinstance(total, _Total):
            _write_total(ws, line, cols, total)
        else:
            _write_row(ws, line, cols, total)
        for i in range(len(cols)):
            cell = ws.cell(line, FIRST_COL + i)
            cell.font = Font(bold=True)
            cell.fill = TOTAL_FILL
            cell.border = Border(top=THIN)
    return ws


def _write_row(ws: Worksheet, line: int, cols: Sequence[Col], row: Any) -> None:
    for i, col in enumerate(cols):
        value = col.value(row)
        cell = ws.cell(line, FIRST_COL + i, value)
        if col.kind in FORMATS and value is not None:
            cell.number_format = FORMATS[col.kind]


@dataclass(frozen=True, slots=True)
class _Total:
    """SÖZLEŞMELER total row: only `in_total` columns, label under the party column."""

    summary: SummaryTotals


def _write_total(ws: Worksheet, line: int, cols: Sequence[Col], total: _Total) -> None:
    for i, col in enumerate(cols):
        if col.in_total:
            cell = ws.cell(line, FIRST_COL + i, col.value(total))
            cell.number_format = FORMATS[col.kind]
        elif col.header == "YÜKLENİCİ / SATICI FİRMA":
            ws.cell(line, FIRST_COL + i, TOTAL_ROW)


async def build_report(
    session: AsyncSession,
    ctx: ServiceContext,
    project_id: uuid.UUID,
    basis: summary.Basis = "approved",
    today: date | None = None,
) -> tuple[str, bytes]:
    """(file name, xlsx bytes) of the project in the legacy tracking-list layout."""
    day = await summary.resolve_today(session, ctx, today)
    rows = await summary.load_project(session, ctx, project_id, basis, day)
    amounts = ctx.can(AMOUNTS_READ, project_id)
    project = await session.get(Project, project_id)
    assert project is not None  # load_project checked access in this org
    units = await names(session, CostCode, {c.unit_id for c, _, _ in rows if c.unit_id})
    parties = await names(session, Party, {c.party_id for c, _, _ in rows})

    contract_rows: list[_ContractRow] = []
    claim_rows: list[_ClaimRow] = []
    by_unit: defaultdict[str, list[ContractSummary]] = defaultdict(list)
    for contract, claims, s in rows:
        unit = units.get(contract.unit_id, "") if contract.unit_id else ""
        party = parties.get(contract.party_id, "")
        rate = advance_rate(contract.advance, contract.amount)
        contract_rows.append(_ContractRow(contract, unit, party, s, rate))
        claim_rows += [_ClaimRow(c, contract, unit, party) for c in claims]
        by_unit[unit].append(s)
    claim_rows.sort(key=lambda r: (r.contract.number, r.claim.period_end, r.claim.claim_no or ""))

    title = f"{TITLE} — {project.code} {project.name}"
    info = f"Taban: {BASIS_TEXT[basis]} · Tarih: {day.strftime('%d.%m.%Y')}"
    wb = Workbook()
    assert wb.active is not None
    wb.remove(wb.active)

    groups = sorted(((u, total_summaries(v)) for u, v in by_unit.items()), key=lambda g: g[0])
    all_summaries = [s for _, _, s in rows]
    ws = _sheet(
        wb, SUMMARY, title, _visible(SUMMARY_COLS, amounts), groups, header_row=5,
        total=(TOTAL_ROW, total_summaries(all_summaries)),
    )  # fmt: skip
    ws.cell(2, FIRST_COL, info)
    ws = _sheet(
        wb, CONTRACTS, title, _visible(CONTRACT_COLS, amounts), contract_rows, header_row=4,
        total=_Total(total_summaries(all_summaries)),
    )  # fmt: skip
    ws.cell(2, FIRST_COL, info)
    ws = _sheet(wb, CLAIMS, title, _visible(CLAIM_COLS, amounts), claim_rows, header_row=4)
    ws.cell(2, FIRST_COL, info)
    _params_sheet(wb, title, await _project_rates(session, project))

    buffer = BytesIO()
    wb.save(buffer)
    return f"takip-listesi-{_ascii(project.code)}-{day.isoformat()}.xlsx", buffer.getvalue()


async def _project_rates(session: AsyncSession, project: Project) -> dict[str, Decimal]:
    params = await get_decimal_parameters(session, project.org_id, project.id, "rate.")
    defaults = ClaimRates()
    keys = set(PARAM_LABELS.values())
    out: dict[str, Decimal] = {}
    for key in keys:
        default: Decimal = getattr(defaults, key.removeprefix("rate."))
        out[key] = params.get(key, default)
    return out


def _params_sheet(wb: Workbook, title: str, rates: dict[str, Decimal]) -> None:
    ws = wb.create_sheet(PARAMS)
    ws.cell(1, FIRST_COL, title).font = Font(bold=True, size=13)
    ws.column_dimensions["B"].width = 40
    ws.column_dimensions["C"].width = 14
    for line, (label, key) in enumerate(PARAM_LABELS.items(), start=3):
        ws.cell(line, FIRST_COL, label)
        cell = ws.cell(line, FIRST_COL + 1, rates[key])
        cell.number_format = FORMATS[RATE]


def _ascii(text: str) -> str:
    keep = "".join(ch if ch.isascii() and (ch.isalnum() or ch in "-_") else "-" for ch in text)
    return keep.strip("-") or "proje"

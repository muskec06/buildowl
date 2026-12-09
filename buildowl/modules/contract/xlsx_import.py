"""Import the "Sözleşme ve Hakediş Takip Listesi" workbook (v2 and simple layouts).

Columns are found by header text (COLUMNS is the single mapping table); nothing depends on
cell positions. Literal values in formula columns are treated as manually entered amounts.
Writes go through the contract service (calc, permissions, audit, events). Re-importing the
same file creates nothing new. Payments (ÖDEME GİRİŞİ, paid advance) belong to finance (Faz 5).
"""

from __future__ import annotations

import uuid
import warnings
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from buildowl.calc import ContractSummary, round_money
from buildowl.core import documents
from buildowl.core.context import ServiceContext, require
from buildowl.core.models import CostCode, Parameter, Party
from buildowl.core.permissions import AMOUNTS_READ
from buildowl.core.text import normalize_key
from buildowl.modules.contract import service
from buildowl.modules.contract.models import Claim, Contract
from buildowl.modules.contract.schemas import ClaimCreate, ContractCreate

CONTRACTS, CLAIMS, SUMMARY, PARAMS = "SÖZLEŞMELER", "HAKEDİŞ", "ÖZET", "PARAMETRELER"

# sheet -> field -> accepted header texts (normalized on lookup)
COLUMNS: dict[str, dict[str, tuple[str, ...]]] = {
    CONTRACTS: {
        "number": ("SIRA NO",),
        "unit": ("BİRİMİ", "BİRİM"),
        "party": ("YÜKLENİCİ / SATICI FİRMA", "FİRMA"),
        "contract_date": ("SÖZLEŞME TARİHİ",),
        "site_handover_date": ("YER TESLİM TARİHİ",),
        "end_date": ("SÖZLEŞME BİTİŞ TARİHİ",),
        "amount": ("SÖZLEŞME BEDELİ (KDV HARİÇ)",),
        "extra_work": ("EK İŞ / BEDEL ARTIŞI",),
        "advance": ("SÖZLEŞME AVANSI",),
        "barter_amount": ("BARTER BEDELİ",),
        "special_terms": ("SÖZLEŞME ÖZEL ŞARTLARI",),
        "retention_rate": ("TEMİNAT %",),
        "overhead_rate": ("GENEL GİDER %",),
        "vat_rate": ("KDV %",),
        "withholding_rate": ("TEVKİFAT %",),
        "stamp_rate": ("DAMGA VERGİSİ %",),
        # cached results used for validation
        "x_current_amount": ("GÜNCEL SÖZLEŞME BEDELİ",),
        "x_total_gross": ("TOPLAM HAKEDİŞ (KDV HARİÇ)",),
        "x_remaining": ("SÖZLEŞMEDEN KALAN",),
        "x_total_retention": ("TEMİNAT TOPLAMI",),
        "x_total_overhead": ("GENEL GİDER KESİNTİSİ",),
        "x_other_deductions": ("DİĞER KESİNTİLER (DAMGA DAHİL)",),  # stamp + other
        "x_advance_offset": ("AVANS MAHSUP EDİLEN",),
        "x_barter_deducted": ("BARTER KESİLEN",),
        "x_remaining_barter": ("KALAN BARTER",),
        "x_total_payable": (
            "TOPLAM NET ÖDENECEK (KDV DAHİL)",
            "TOPLAM HAKEDİŞ ÖDEMESİ (KDV DAHİL)",
        ),
    },
    CLAIMS: {
        "number": ("SIRA NO",),
        "period_end": ("HAKEDİŞ DÖNEMİ (AY SONU)",),
        "claim_no": ("HAKEDİŞ NO",),
        "gross": ("BRÜT HAKEDİŞ (KDV HARİÇ)",),
        "retention_manual": ("TEMİNAT",),
        "overhead_manual": ("GENEL GİDER",),
        "advance_offset_manual": ("AVANS MAHSUBU",),
        "barter": ("BARTER KESİNTİSİ",),
        "stamp_manual": ("DAMGA VERGİSİ",),
        "other": ("DİĞER KESİNTİ",),
        "other_note": ("DİĞER KESİNTİ AÇIKLAMASI",),
        "vat_manual": ("KDV",),
        "withholding_manual": ("KDV TEVKİFATI",),
        "note": ("AÇIKLAMA",),
        "x_payable": ("ÖDENECEK TUTAR (KDV DAHİL)",),
    },
    SUMMARY: {
        "unit": ("BİRİM",),
        "current_amount": ("GÜNCEL SÖZLEŞME BEDELİ",),
        "total_gross": ("TOPLAM HAKEDİŞ (BRÜT)",),
        "remaining": ("SÖZLEŞMEDEN KALAN",),
        "total_retention": ("TEMİNAT",),
        "total_overhead": ("GENEL GİDER",),
        "other_deductions": ("DİĞER KESİNTİLER",),
        "advance_offset": ("AVANS MAHSUP",),
        "remaining_barter": ("KALAN BARTER",),
        "total_payable": ("TOPLAM NET ÖDENECEK", "TOPLAM HAKEDİŞ ÖDEMESİ (KDV DAHİL)"),
    },
}
PARAM_LABELS: dict[str, str] = {
    "TEMİNAT KESİNTİSİ ORANI": "rate.retention",
    "GENEL GİDER KESİNTİSİ ORANI": "rate.overhead",
    "KDV ORANI": "rate.vat",
    "KDV TEVKİFAT ORANI (YOKSA 0)": "rate.withholding",
    "DAMGA VERGİSİ ORANI (BİNDE 9,48)": "rate.stamp",
}
INPUT_FIELDS = (
    "amount", "extra_work", "advance", "barter_amount",
    "contract_date", "site_handover_date", "end_date",
)  # fmt: skip
TOTAL_ROW = "TOPLAM"


class WorkbookFormatError(ValueError):
    pass


IMPORT_NOTE = "imported from Excel"


@dataclass
class Row:
    line: int
    values: dict[str, Any]  # entered values (formulas removed)
    cached: dict[str, Any]  # Excel's computed values


@dataclass
class ParsedWorkbook:
    contracts: list[Row]
    claims: list[Row]
    summary: list[Row]
    params: dict[str, Decimal]


@dataclass
class ImportReport:
    contracts_created: int = 0
    contracts_existing: int = 0
    claims_created: int = 0
    claims_existing: int = 0
    parties_created: int = 0
    units_created: int = 0
    conflicts: list[str] = field(default_factory=list[str])
    mismatches: list[str] = field(default_factory=list[str])

    @property
    def ok(self) -> bool:
        return not self.conflicts and not self.mismatches

    def lines(self) -> list[str]:
        head = (
            f"contracts: +{self.contracts_created} (existing {self.contracts_existing}), "
            f"claims: +{self.claims_created} (existing {self.claims_existing}), "
            f"parties: +{self.parties_created}, units: +{self.units_created}"
        )
        return [
            head,
            *(f"CONFLICT {c}" for c in self.conflicts),
            *(f"MISMATCH {m}" for m in self.mismatches),
            "validation: OK" if self.ok else "validation: FAILED",
        ]


# --- reading ---------------------------------------------------------------------------


def _is_formula(value: Any) -> bool:
    return isinstance(value, str) and value.startswith("=")


def _blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _header_map(ws: Worksheet, sheet: str) -> tuple[int, dict[str, int]]:
    wanted = {f: {normalize_key(h) for h in hs} for f, hs in COLUMNS[sheet].items()}
    first = normalize_key(COLUMNS[sheet][next(iter(COLUMNS[sheet]))][0])
    for r in range(1, 15):
        headers = {
            normalize_key(c.value): c.column
            for c in ws[r]
            if not _blank(c.value) and isinstance(c.column, int)
        }
        if first in headers:
            found = {
                f: next(headers[h] for h in hs if h in headers)
                for f, hs in wanted.items()
                if any(h in headers for h in hs)
            }
            return r, found
    raise WorkbookFormatError(f"{sheet}: header row not found")


def _read_rows(ws: Worksheet, cached_ws: Worksheet, sheet: str, key: str) -> list[Row]:
    header, cols = _header_map(ws, sheet)
    if key not in cols:
        raise WorkbookFormatError(f"{sheet}: column for {key!r} not found")
    rows: list[Row] = []
    for r in range(header + 1, ws.max_row + 1):
        if _blank(ws.cell(r, cols[key]).value) and _blank(cached_ws.cell(r, cols[key]).value):
            continue
        values = {f: ws.cell(r, c).value for f, c in cols.items()}
        values = {f: (None if _is_formula(v) else v) for f, v in values.items()}
        cached = {f: cached_ws.cell(r, c).value for f, c in cols.items()}
        rows.append(Row(r, values, cached))
    return rows


def _params(ws: Worksheet) -> dict[str, Decimal]:
    found: dict[str, Decimal] = {}
    for row in ws.iter_rows(min_row=1, max_row=40, max_col=4):
        cells = [c.value for c in row]
        for i, value in enumerate(cells[:-1]):
            key = PARAM_LABELS.get(normalize_key(value)) if not _blank(value) else None
            nxt = cells[i + 1]
            if key and isinstance(nxt, int | float | Decimal) and not isinstance(nxt, bool):
                found[key] = to_decimal_cell(nxt)
    return found


def read_workbook(path: Path) -> ParsedWorkbook:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # print-area definitions openpyxl cannot parse
        wb = openpyxl.load_workbook(path)
        cached = openpyxl.load_workbook(path, data_only=True)
    for sheet in (CONTRACTS, CLAIMS):
        if sheet not in wb.sheetnames:
            raise WorkbookFormatError(f"sheet {sheet!r} missing")
    summary: list[Row] = []
    if SUMMARY in wb.sheetnames:
        rows = _read_rows(wb[SUMMARY], cached[SUMMARY], SUMMARY, "unit")
        for row in rows:  # unit rows until the TOTAL row; cached values only
            if normalize_key(row.cached["unit"]) == TOTAL_ROW:
                break
            summary.append(row)
    return ParsedWorkbook(
        contracts=[
            r
            for r in _read_rows(wb[CONTRACTS], cached[CONTRACTS], CONTRACTS, "party")
            if not _blank(r.values.get("number"))
        ],
        claims=[
            r
            for r in _read_rows(wb[CLAIMS], cached[CLAIMS], CLAIMS, "gross")
            if not _blank(r.values.get("number"))
        ],
        summary=summary,
        params=_params(wb[PARAMS]) if PARAMS in wb.sheetnames else {},
    )


# --- value conversion ------------------------------------------------------------------


def to_decimal_cell(value: Any) -> Decimal:
    """Exact Decimal of a typed cell: repr() is the shortest round-trip of the typed float."""
    if isinstance(value, float):
        return Decimal(repr(value))
    return Decimal(str(value).strip().replace(" ", ""))


def _money(value: Any) -> Decimal | None:
    return None if _blank(value) else round_money(to_decimal_cell(value))


def _text(value: Any) -> str | None:
    if _blank(value):
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value).strip()


def _date(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    return value if isinstance(value, date) else None


# --- writing ---------------------------------------------------------------------------


async def _party(session: AsyncSession, ctx: ServiceContext, name: str, rep: ImportReport) -> Party:
    parties = await session.scalars(select(Party).where(Party.org_id == ctx.org_id))
    for p in parties:
        if normalize_key(p.name) == normalize_key(name):
            return p
    party = Party(org_id=ctx.org_id, name=name, roles=["subcontractor"])
    with ctx.acting():
        session.add(party)
        await session.flush()
    rep.parties_created += 1
    return party


async def _unit(
    session: AsyncSession, ctx: ServiceContext, name: str, rep: ImportReport
) -> CostCode:
    roots = await session.scalars(
        select(CostCode).where(CostCode.org_id == ctx.org_id, CostCode.parent_id.is_(None))
    )
    for u in roots:
        if normalize_key(u.name) == normalize_key(name) or u.code == normalize_key(name):
            return u
    code = f"U{uuid.uuid4().hex[:6].upper()}"
    unit = CostCode(org_id=ctx.org_id, code=code, name=name.strip().title(), sort_order=100)
    with ctx.acting():
        session.add(unit)
        await session.flush()
    rep.units_created += 1
    return unit


async def _project_params(
    session: AsyncSession, ctx: ServiceContext, project_id: uuid.UUID, params: dict[str, Decimal]
) -> None:
    """The workbook's PARAMETRELER become this project's rate parameters."""
    for key, value in params.items():
        row = await session.scalar(
            select(Parameter).where(
                Parameter.org_id == ctx.org_id,
                Parameter.project_id == project_id,
                Parameter.key == key,
            )
        )
        with ctx.acting():
            if row is None:
                session.add(
                    Parameter(org_id=ctx.org_id, project_id=project_id, key=key, value=str(value))
                )
            elif Decimal(row.value) != value:
                row.value = str(value)
    await session.flush()


def _contract_input(
    row: Row, project_id: uuid.UUID, party: Party, unit: CostCode | None
) -> ContractCreate:
    v = row.values
    data: dict[str, Any] = {
        "project_id": project_id,
        "number": _text(v["number"]),
        "party_id": party.id,
        "unit_id": unit.id if unit else None,
        "contract_date": _date(v.get("contract_date")),
        "site_handover_date": _date(v.get("site_handover_date")),
        "end_date": _date(v.get("end_date")),
        "amount": _money(v.get("amount")) or Decimal(0),
        "extra_work": _money(v.get("extra_work")) or Decimal(0),
        "advance": _money(v.get("advance")) or Decimal(0),
        "barter_amount": _money(v.get("barter_amount")) or Decimal(0),
        "special_terms": _text(v.get("special_terms")),
    }
    for rate in ("retention_rate", "overhead_rate", "vat_rate", "withholding_rate", "stamp_rate"):
        if not _blank(v.get(rate)):  # literal value = contract-specific rate
            data[rate] = to_decimal_cell(v[rate])
    return ContractCreate.model_validate(data)


def _claim_input(row: Row) -> ClaimCreate:
    v = row.values
    data: dict[str, Any] = {
        "period_end": _date(v.get("period_end")),
        "claim_no": _text(v.get("claim_no")),
        "gross": _money(v["gross"]),
        "barter": _money(v.get("barter")) or Decimal(0),
        "other": _money(v.get("other")) or Decimal(0),
        "other_note": _text(v.get("other_note")),
        "note": _text(v.get("note")),
    }
    for f in (
        "retention_manual", "overhead_manual", "advance_offset_manual",
        "stamp_manual", "vat_manual", "withholding_manual",
    ):  # fmt: skip
        data[f] = _money(v.get(f))
    return ClaimCreate.model_validate(data)


def _claim_key(period_end: date, claim_no: str | None, gross: Decimal) -> tuple[Any, ...]:
    return (period_end, claim_no) if claim_no else (period_end, None, gross)


async def _approve(
    session: AsyncSession, ctx: ServiceContext, doc_type: str, entity_id: uuid.UUID
) -> None:
    doc = await documents.get_document(session, ctx, doc_type, entity_id)
    await documents.import_approved(session, ctx, doc, IMPORT_NOTE)


async def import_workbook(
    session: AsyncSession,
    ctx: ServiceContext,
    path: Path,
    project_id: uuid.UUID,
    today: date,
    approve: bool = False,
) -> ImportReport:
    """Import and validate. The caller commits (or rolls back for a dry run).

    `approve`: record the new contracts and claims as approved historical data (D-070)."""
    require(ctx, "contract.write", project_id)
    require(ctx, AMOUNTS_READ, project_id)  # validation compares amounts
    book = read_workbook(path)
    rep = ImportReport()
    await _project_params(session, ctx, project_id, book.params)

    existing = {
        c.number: c
        for c in await session.scalars(
            select(Contract).where(Contract.org_id == ctx.org_id, Contract.project_id == project_id)
        )
    }
    contracts: dict[str, Contract] = {}
    units: dict[uuid.UUID, str] = {}
    for row in book.contracts:
        party = await _party(session, ctx, str(row.values["party"]).strip(), rep)
        unit_name = _text(row.values.get("unit"))
        unit = await _unit(session, ctx, unit_name, rep) if unit_name else None
        data = _contract_input(row, project_id, party, unit)
        found = existing.get(data.number)
        if found is None:
            found = await service.create_contract(session, ctx, data)
            rep.contracts_created += 1
            if approve:
                await _approve(session, ctx, service.CONTRACT_DOC, found.id)
        else:
            rep.contracts_existing += 1
            diff = [f for f in INPUT_FIELDS if getattr(found, f) != getattr(data, f)]
            if diff:
                rep.conflicts.append(
                    f"{CONTRACTS} row {row.line}: contract {data.number} differs in "
                    f"{', '.join(diff)} (not changed)"
                )
        contracts[data.number] = found
        if unit is not None:
            units[found.id] = normalize_key(unit.name)

    for row in book.claims:
        number = _text(row.values["number"]) or ""
        contract = contracts.get(number)
        if contract is None:
            rep.conflicts.append(f"{CLAIMS} row {row.line}: unknown contract {number!r}")
            continue
        data = _claim_input(row)
        stored = await session.scalars(select(Claim).where(Claim.contract_id == contract.id))
        keys = {_claim_key(c.period_end, c.claim_no, c.gross): c for c in stored}
        match = keys.get(_claim_key(data.period_end, data.claim_no, data.gross))
        if match is None:
            claim = await service.record_claim(session, ctx, contract.id, data)
            rep.claims_created += 1
            if approve:
                await _approve(session, ctx, service.CLAIM_DOC, claim.id)
        else:
            rep.claims_existing += 1
            if match.gross != data.gross:
                rep.conflicts.append(
                    f"{CLAIMS} row {row.line}: claim {number}/{data.claim_no} gross "
                    f"{match.gross} in database, {data.gross} in file (not changed)"
                )

    await _validate(session, ctx, book, contracts, units, today, rep)
    return rep


# --- validation ------------------------------------------------------------------------


def _excel(value: Any) -> Decimal | None:
    if _blank(value) or isinstance(value, str):
        return None
    return round_money(to_decimal_cell(value))


async def _validate(
    session: AsyncSession,
    ctx: ServiceContext,
    book: ParsedWorkbook,
    contracts: dict[str, Contract],
    units: dict[uuid.UUID, str],
    today: date,
    rep: ImportReport,
) -> None:
    summaries: dict[uuid.UUID, ContractSummary] = {}
    for contract in contracts.values():
        out = await service.contract_summary(session, ctx, contract.id, today)
        summaries[contract.id] = ContractSummary(
            **{f: getattr(out, f) for f in ContractSummary.__dataclass_fields__}
        )

    # per claim: payable
    payables: dict[tuple[str, Any], list[Decimal]] = defaultdict(list)
    for contract in contracts.values():
        for c in await service.list_claims(session, ctx, contract.id):
            payables[(contract.number, _claim_key(c.period_end, c.claim_no, c.gross))].append(
                c.payable
            )
    for row in book.claims:
        expected = _excel(row.cached.get("x_payable"))
        if expected is None:
            continue
        data = _claim_input(row)
        key = (
            _text(row.values["number"]) or "",
            _claim_key(data.period_end, data.claim_no, data.gross),
        )
        actual = payables.get(key, [])
        if expected not in actual:
            rep.mismatches.append(
                f"{CLAIMS} row {row.line}: payable Excel {expected}, database {actual or '-'}"
            )

    # per contract: cached result columns
    for row in book.contracts:
        contract = contracts.get(_text(row.values["number"]) or "")
        if contract is None:
            continue
        summary = summaries[contract.id]
        for f, value in row.cached.items():
            expected = _excel(value) if f.startswith("x_") else None
            actual = getattr(summary, f[2:], None) if f.startswith("x_") else None
            if expected is not None and actual is not None and actual != expected:
                rep.mismatches.append(
                    f"{CONTRACTS} row {row.line}: {f[2:]} Excel {expected}, database {actual}"
                )

    # per unit: ÖZET totals
    by_unit: dict[str, dict[str, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
    for cid, summary in summaries.items():
        for f in COLUMNS[SUMMARY]:
            if f != "unit":
                by_unit[units.get(cid, "")][f] += getattr(summary, f)
    for row in book.summary:
        unit = normalize_key(row.cached["unit"])
        for f, value in row.cached.items():
            expected = _excel(value) if f != "unit" else None
            if expected is None:
                continue
            actual = by_unit[unit][f] if unit in by_unit else Decimal(0)
            if actual != expected:
                rep.mismatches.append(
                    f"{SUMMARY} row {row.line} ({unit}): {f} Excel {expected}, database {actual}"
                )

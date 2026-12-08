"""Read calc inputs straight from examples/Sozlesme_Takip_Listesi_v2.xlsx at test time.

Real company data: nothing from the rows is copied into the repository (D-022). Only input
(yellow) cells are read; formula cells are treated as "calculated", literal values in formula
columns as manual overrides. Cached formula results are exposed for cross-checking.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import openpyxl

from buildowl.calc import (
    ClaimOverrides,
    ClaimRates,
    ClaimResult,
    ContractTerms,
    Payment,
    PaymentKind,
    advance_rate,
    calculate_claim,
)

V2_PATH = Path(__file__).resolve().parents[2] / "examples" / "Sozlesme_Takip_Listesi_v2.xlsx"
PAYMENT_KINDS = {
    "Avans": PaymentKind.ADVANCE,
    "Hakediş": PaymentKind.CLAIM,
    "Barter": PaymentKind.BARTER,
    "Diğer": PaymentKind.OTHER,
}


def _dec(value: Any) -> Decimal:
    if value in (None, ""):
        return Decimal(0)
    # openpyxl gives float for typed numbers; repr() is the shortest exact round-trip of the
    # literal the user typed (2-place money), not the binary expansion.
    return Decimal(repr(value)) if isinstance(value, float) else Decimal(value)


def _override(value: Any) -> Decimal | None:
    if value in (None, "") or (isinstance(value, str) and value.startswith("=")):
        return None
    return _dec(value)


def _date(value: Any) -> date | None:
    return value.date() if isinstance(value, datetime) else value


@dataclass
class V2Contract:
    terms: ContractTerms
    rates: ClaimRates
    claims: list[ClaimResult] = field(default_factory=list)
    payments: list[Payment] = field(default_factory=list)
    cached: dict[str, Any] = field(default_factory=dict)


def load_v2(path: Path = V2_PATH) -> dict[int, V2Contract]:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = openpyxl.load_workbook(path)
        cached_wb = openpyxl.load_workbook(path, data_only=True)
    params = wb["PARAMETRELER"]
    defaults = {
        k: _dec(params[f"C{r}"].value)
        for k, r in (
            ("retention", 4),
            ("overhead", 5),
            ("vat", 6),
            ("withholding", 7),
            ("stamp", 8),
        )
    }

    sheet, cached_sheet = wb["SÖZLEŞMELER"], cached_wb["SÖZLEŞMELER"]
    contracts: dict[int, V2Contract] = {}
    for r in range(5, 55):
        if sheet[f"D{r}"].value in (None, ""):
            continue
        no = int(sheet[f"B{r}"].value)
        amount, advance = _dec(sheet[f"H{r}"].value), _dec(sheet[f"K{r}"].value)

        def rate(col: str, key: str, r: int = r) -> Decimal:
            own = _override(sheet[f"{col}{r}"].value)
            return own if own is not None else defaults[key]

        own_adv = _override(sheet[f"AG{r}"].value)
        contracts[no] = V2Contract(
            terms=ContractTerms(
                amount=amount,
                extra_work=_dec(sheet[f"I{r}"].value),
                advance=advance,
                barter_amount=_dec(sheet[f"M{r}"].value),
                end_date=_date(sheet[f"G{r}"].value),
            ),
            rates=ClaimRates(
                retention=rate("AE", "retention"),
                overhead=rate("AF", "overhead"),
                advance=own_adv if own_adv is not None else advance_rate(advance, amount),
                stamp=rate("AJ", "stamp"),
                vat=rate("AH", "vat"),
                withholding=rate("AI", "withholding"),
            ),
            cached={c.column_letter: c.value for c in cached_sheet[r]},
        )

    claims = wb["HAKEDİŞ"]
    for r in range(5, 505):
        if claims[f"B{r}"].value in (None, "") or claims[f"G{r}"].value in (None, ""):
            continue
        c = contracts[int(claims[f"B{r}"].value)]
        v = {col: claims[f"{col}{r}"].value for col in "GHIJKLMQR"}
        c.claims.append(
            calculate_claim(
                _dec(v["G"]),
                c.rates,
                barter=_dec(v["K"]),
                other=_dec(v["M"]),
                overrides=ClaimOverrides(
                    retention=_override(v["H"]),
                    overhead=_override(v["I"]),
                    advance_offset=_override(v["J"]),
                    stamp=_override(v["L"]),
                    vat=_override(v["Q"]),
                    withholding=_override(v["R"]),
                ),
            )
        )

    pays = wb["ÖDEME GİRİŞİ"]
    for r in range(5, 505):
        if pays[f"C{r}"].value in (None, "") or pays[f"G{r}"].value in (None, ""):
            continue
        contracts[int(pays[f"C{r}"].value)].payments.append(
            Payment(kind=PAYMENT_KINDS[pays[f"F{r}"].value], amount=_dec(pays[f"G{r}"].value))
        )
    return contracts

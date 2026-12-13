"""Golden test: v2 Excel totals (PROJECT.md section 6) must match to the cent."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from buildowl.calc import ContractSummary, explain_claim, explained_total, summarize_contract
from tests.golden.v2_workbook import V2Contract, load_v2

TODAY = date(2026, 12, 8)

# Section 6 totals (only totals are recorded; see D-022).
EXPECTED = {
    "contract_amount": Decimal("141829452.00"),
    "total_gross": Decimal("54720227.30"),
    "total_retention": Decimal("2739983.15"),
    "total_overhead": Decimal("273601.13"),
    "total_stamp": Decimal("518747.75"),
    "remaining_barter": Decimal("42293723.02"),
    "total_payable": Decimal("48733132.59"),
}

# Contract sheet column -> summary field, for cross-checking Excel's cached results.
CACHED_COLUMNS = {
    "J": "current_amount",
    "L": "advance_paid",
    "N": "barter_deducted",
    "O": "total_gross",
    "Q": "remaining",
    "R": "total_retention",
    "S": "total_overhead",
    "U": "advance_offset",
    "V": "remaining_advance",
    "W": "remaining_barter",
    "X": "total_payable",
    "Y": "claim_payments",
    "Z": "remaining_debt",
}


@pytest.fixture(scope="module")
def v2() -> list[tuple[V2Contract, ContractSummary]]:
    contracts = load_v2()
    assert contracts, "v2 workbook has no contracts"
    return [
        (c, summarize_contract(c.terms, c.claims, c.payments, TODAY)) for c in contracts.values()
    ]


def test_v2_totals(v2: list[tuple[V2Contract, ContractSummary]]) -> None:
    actual = {
        "contract_amount": sum((c.terms.amount for c, _ in v2), Decimal(0)),
        **{
            k: sum((getattr(s, k) for _, s in v2), Decimal(0))
            for k in EXPECTED
            if k != "contract_amount"
        },
    }
    assert actual == EXPECTED


def test_v2_matches_excel_cached_values(v2: list[tuple[V2Contract, ContractSummary]]) -> None:
    for contract, summary in v2:
        for col, attr in CACHED_COLUMNS.items():
            excel = Decimal(repr(contract.cached[col])).quantize(Decimal("0.01"))
            assert getattr(summary, attr) == excel, (col, attr)


def test_v2_claim_explanations_add_up(v2: list[tuple[V2Contract, ContractSummary]]) -> None:
    """Assistant explanation (D-136): the steps of every v2 claim add up to its payable."""
    total = Decimal(0)
    for contract, _ in v2:
        for claim in contract.claims:
            assert explained_total(explain_claim(claim, contract.rates)) == claim.payable
            total += claim.payable
    assert total == EXPECTED["total_payable"]

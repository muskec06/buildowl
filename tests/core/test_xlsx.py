from __future__ import annotations

from datetime import date
from decimal import Decimal
from io import BytesIO

import openpyxl
import pytest

from buildowl.core import xlsx
from buildowl.core.i18n import translate
from buildowl.core.modules import load_modules
from buildowl.core.xlsx import Column, apply_view, select_columns, write_table

COLS = [Column("name", "Ad"), Column("amount", "Tutar", "money"), Column("day", "Gün", "date")]
ROWS: list[xlsx.Row] = [
    {"name": "İzmir Şantiye", "amount": Decimal("10.10"), "day": date(2026, 1, 2)},
    {"name": "ankara", "amount": None, "day": None},
    {"name": "Bursa", "amount": Decimal("9.99"), "day": date(2026, 3, 1)},
    {"name": "istanbul", "amount": Decimal("100.00"), "day": date(2026, 2, 1)},
]


def test_text_filter_folds_turkish_case() -> None:
    assert [r["name"] for r in apply_view(ROWS, COLS, "izmir şan")] == ["İzmir Şantiye"]
    assert [r["name"] for r in apply_view(ROWS, COLS, "İSTANBUL")] == ["istanbul"]
    assert apply_view(ROWS, COLS, "yok") == []


def test_sort_exact_decimals_empty_last_both_ways() -> None:
    up = apply_view(ROWS, COLS, sort=[("amount", False)])
    assert [r["amount"] for r in up] == [Decimal("9.99"), Decimal("10.10"), Decimal("100.00"), None]
    down = apply_view(ROWS, COLS, sort=[("amount", True)])
    assert [r["amount"] for r in down] == [
        Decimal("100.00"),
        Decimal("10.10"),
        Decimal("9.99"),
        None,
    ]
    by_name = apply_view(ROWS, COLS, sort=[("name", False)])
    assert [r["name"] for r in by_name] == ["ankara", "Bursa", "istanbul", "İzmir Şantiye"]
    assert apply_view(ROWS, COLS, sort=[("unknown", True)]) == list(ROWS)


def test_write_table_values_and_formats() -> None:
    data = write_table("Liste", COLS, apply_view(ROWS, COLS, sort=[("day", False)]))
    ws = openpyxl.load_workbook(BytesIO(data)).active
    assert ws is not None
    assert [c.value for c in ws[3]] == ["Ad", "Tutar", "Gün"]
    assert ws.cell(4, 1).value == "İzmir Şantiye"
    assert ws.cell(4, 2).value == pytest.approx(10.10) and ws.cell(4, 2).number_format == "#,##0.00"
    assert ws.cell(4, 3).number_format == "DD.MM.YYYY"
    assert ws.max_row == 3 + len(ROWS)


def test_select_columns_and_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    keep = select_columns(COLS, ["day", "amount", "nope"], lambda c: c.kind != "money")
    assert [c.key for c in keep] == ["day"]
    assert [c.key for c in select_columns(COLS, [], lambda c: True)] == ["name", "amount", "day"]
    monkeypatch.setattr(xlsx, "MAX_ROWS", 2)
    with pytest.raises(xlsx.ExportTooLarge):
        write_table("Liste", COLS, ROWS)


def test_module_catalog_is_merged() -> None:
    load_modules()
    assert translate("contract.list.title") == "Sözleşmeler"
    assert translate("contract.list.title", "en") == "Contracts"
    assert translate("status.approved", "en") == "Approved"

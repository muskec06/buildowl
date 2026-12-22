from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from buildowl.core.list_export import FETCH, arrange, limited
from buildowl.core.listing import ListView
from buildowl.core.xlsx import ExportTooLarge, Row

ROWS: list[Row] = [
    {"name": n, "total": t, "day": d}
    for n, t, d in (
        ("Zirve", Decimal("1250000.50"), date(2026, 12, 1)),
        ("çınar", Decimal("999.99"), None),
        ("Cem", None, date(2026, 1, 31)),
        ("İnci", Decimal("0.10"), date(2027, 1, 1)),
        ("Ilgaz", Decimal("1000"), date(2026, 12, 2)),
    )
]


def _names(**view: Any) -> list[Any]:
    return [r["name"] for r in arrange(ROWS, ["name", "total", "day"], ListView(**view))]


def test_sorts_like_the_database_lists() -> None:
    assert _names() == ["Zirve", "çınar", "Cem", "İnci", "Ilgaz"]
    assert _names(sort=["name"]) == ["Cem", "çınar", "Ilgaz", "İnci", "Zirve"]
    assert _names(sort=["total"]) == ["İnci", "çınar", "Ilgaz", "Zirve", "Cem"]
    assert _names(sort=["total:desc"]) == ["Zirve", "Ilgaz", "çınar", "İnci", "Cem"]
    assert _names(sort=["day", "unknown"])[-1] == "çınar"


def test_words_are_found_as_shown() -> None:
    assert _names(q="1.250.000,50") == _names(q="1,250,000.50") == ["Zirve"]
    assert _names(q="12.2026 ilg") == []  # i and ı are different letters
    assert _names(q="12.2026 ılg") == ["Ilgaz"]


def test_columns_left_out_decide_nothing() -> None:
    view = ListView(q="999", sort=["total"])
    assert arrange(ROWS, ["name", "day"], view) == []
    assert arrange(ROWS, ["name", "day"], ListView(sort=["total"])) == ROWS


def test_too_many_rows_are_refused() -> None:
    with pytest.raises(ExportTooLarge):
        limited(range(FETCH))

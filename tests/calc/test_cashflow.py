from datetime import date
from decimal import Decimal

from buildowl.calc import CashItem, CashKind, cash_flow, month_end

D = Decimal
P, S = CashKind.PAID, CashKind.SCHEDULED


def test_month_end_and_boundaries() -> None:
    assert month_end(date(2028, 2, 3)) == date(2028, 2, 29)
    items = [
        CashItem(date(2026, 10, 31), D("100.00"), P),  # last day stays in October
        CashItem(date(2026, 11, 1), D("50.25"), P),
        CashItem(date(2027, 1, 15), D("1000.00"), S),  # December is empty, still listed
    ]
    flow = cash_flow(items, open_debt=D("7.5"))
    assert [m.month for m in flow.months] == [
        date(2026, 10, 31), date(2026, 11, 30), date(2026, 12, 31), date(2027, 1, 31)
    ]  # fmt: skip
    assert [m.cumulative for m in flow.months] == [D("100.00"), D("150.25"), D("150.25"),
                                                   D("1150.25")]  # fmt: skip
    assert (flow.paid, flow.scheduled, flow.total, flow.open_debt) == (
        D("150.25"), D("1000.00"), D("1150.25"), D("7.50")
    )  # fmt: skip


def test_window_opening_and_cut() -> None:
    items = [
        CashItem(date(2026, 9, 30), D("10.00"), P),
        CashItem(date(2026, 11, 30), D("20.00"), P),
        CashItem(date(2027, 3, 1), D("30.00"), S),
    ]
    flow = cash_flow(items, start=date(2026, 11, 1), end=date(2026, 12, 31))
    assert flow.opening == D("10.00")
    assert [(m.total, m.cumulative) for m in flow.months] == [
        (D("20.00"), D("30.00")), (D("0.00"), D("30.00"))
    ]  # fmt: skip
    assert flow.total == D("20.00")  # inside the window only


def test_empty() -> None:
    flow = cash_flow([])
    assert flow.months == [] and flow.total == D("0")

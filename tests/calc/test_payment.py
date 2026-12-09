from decimal import Decimal

from buildowl.calc import allocated_total, target_open, unallocated

D = Decimal


def test_unallocated_and_open() -> None:
    assert unallocated(D("100.00"), [D("30.01"), D("20")]) == D("49.99")
    assert allocated_total([]) == D(0)
    assert target_open(D("103552.00"), [D("60000"), D("43552")]) == D("0.00")
    assert target_open(D("10.00"), [D("12.50")]) == D("-2.50")

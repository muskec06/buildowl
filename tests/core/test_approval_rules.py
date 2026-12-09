from decimal import Decimal

import pytest

from buildowl.core.approvals import RuleSpec, applies


@pytest.mark.parametrize(
    ("low", "high", "amount", "expected"),
    [
        (None, None, None, True),
        (None, None, Decimal("0.00"), True),
        (Decimal("100000.00"), None, Decimal("100000.00"), False),  # at the limit: lower level
        (Decimal("100000.00"), None, Decimal("100000.01"), True),
        (None, Decimal("100000.00"), Decimal("100000.00"), True),
        (None, Decimal("100000.00"), Decimal("100000.01"), False),
        (Decimal("10.00"), Decimal("20.00"), Decimal("10.01"), True),
        (Decimal("10.00"), Decimal("20.00"), None, False),  # limited rules need an amount
    ],
)
def test_limits(
    low: Decimal | None, high: Decimal | None, amount: Decimal | None, expected: bool
) -> None:
    assert applies(RuleSpec(1, "approver", low, high), amount) is expected

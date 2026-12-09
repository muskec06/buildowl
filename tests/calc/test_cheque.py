from datetime import date

import pytest

from buildowl.calc import ChequeDirection, ChequeStatus, can_move, initial_status, is_overdue

S = ChequeStatus
ALLOWED = {
    (S.PORTFOLIO, S.ENDORSED), (S.PORTFOLIO, S.PAID), (S.PORTFOLIO, S.RETURNED),
    (S.PORTFOLIO, S.BOUNCED), (S.ISSUED, S.PAID), (S.ISSUED, S.RETURNED),
    (S.ISSUED, S.BOUNCED), (S.ENDORSED, S.PAID), (S.ENDORSED, S.RETURNED),
    (S.ENDORSED, S.BOUNCED),
}  # fmt: skip


@pytest.mark.parametrize("current", list(S))
@pytest.mark.parametrize("target", list(S))
def test_every_transition(current: S, target: S) -> None:
    assert can_move(current, target) is ((current, target) in ALLOWED)


def test_initial_status() -> None:
    assert initial_status(ChequeDirection.ISSUED) is S.ISSUED
    assert initial_status(ChequeDirection.RECEIVED) is S.PORTFOLIO


def test_overdue() -> None:
    due, today = date(2026, 12, 1), date(2026, 12, 9)
    assert is_overdue(S.PORTFOLIO, due, today) and is_overdue(S.ENDORSED, due, today)
    assert is_overdue(S.BOUNCED, due, today)  # the money never came
    assert not is_overdue(S.PAID, due, today) and not is_overdue(S.RETURNED, due, today)
    assert not is_overdue(S.ISSUED, today, today)  # due today is not late yet

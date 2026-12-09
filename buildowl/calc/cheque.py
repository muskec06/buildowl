"""Cheque status machine (PROJECT.md section 5 "Cheque"). Pure: no I/O."""

from __future__ import annotations

from datetime import date
from enum import StrEnum

from buildowl.calc.warnings import cheque_overdue


class ChequeDirection(StrEnum):
    ISSUED = "issued"  # verilen: our cheque, handed to a party
    RECEIVED = "received"  # alınan: a party's cheque in our portfolio


class ChequeStatus(StrEnum):
    PORTFOLIO = "portfolio"  # portföyde (received)
    ISSUED = "issued"  # verildi (issued)
    ENDORSED = "endorsed"  # ciro edildi (received, passed on to a party)
    PAID = "paid"  # ödendi / tahsil edildi
    RETURNED = "returned"  # iade
    BOUNCED = "bounced"  # karşılıksız


_CLOSING = (ChequeStatus.PAID, ChequeStatus.RETURNED, ChequeStatus.BOUNCED)
SETTLED = frozenset({ChequeStatus.PAID, ChequeStatus.RETURNED})
TERMINAL = frozenset(_CLOSING)

TRANSITIONS: dict[ChequeStatus, frozenset[ChequeStatus]] = {
    ChequeStatus.PORTFOLIO: frozenset({ChequeStatus.ENDORSED, *_CLOSING}),
    ChequeStatus.ISSUED: frozenset(_CLOSING),
    ChequeStatus.ENDORSED: frozenset(_CLOSING),
    ChequeStatus.PAID: frozenset(),
    ChequeStatus.RETURNED: frozenset(),
    ChequeStatus.BOUNCED: frozenset(),
}


def initial_status(direction: ChequeDirection) -> ChequeStatus:
    return ChequeStatus.ISSUED if direction is ChequeDirection.ISSUED else ChequeStatus.PORTFOLIO


def can_move(current: ChequeStatus, target: ChequeStatus) -> bool:
    return target in TRANSITIONS[current]


def is_overdue(status: ChequeStatus, due_date: date, today: date) -> bool:
    """Due date passed and the cheque is neither paid nor returned (a bounced cheque stays
    a warning: the money never came)."""
    return cheque_overdue(due_date, today, settled=status in SETTLED)

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from buildowl.modules.schedule.delays import find_delays
from buildowl.modules.schedule.models import Activity

TODAY = date(2026, 12, 13)


def _a(code: str, **kw: Any) -> Activity:
    base: dict[str, Any] = {
        "id": uuid.uuid4(), "project_id": uuid.uuid4(), "code": code, "name": f"Örnek {code}",
        "critical": False, "planned_start": date(2026, 12, 1), "planned_finish": date(2026, 12, 20),
        "baseline_finish": date(2026, 12, 20), "actual_start": date(2026, 12, 1),
        "actual_finish": None,
    }  # fmt: skip
    return Activity(**(base | kw))


def test_slips_and_overdue_dates_most_slipped_first() -> None:
    found = find_delays(
        [
            _a("A10"),  # on time, started
            _a("A20", planned_finish=date(2026, 12, 25)),  # slipped 5 days
            _a("A30", planned_finish=date(2026, 12, 30), critical=True),  # slipped 10
            _a("A40", actual_start=None),  # start passed, not started
            _a("A50", planned_finish=date(2026, 12, 10)),  # finish passed (early vs baseline)
            _a("A60", planned_finish=date(2027, 1, 30), actual_finish=date(2026, 12, 5)),  # done
            _a("A70", baseline_finish=None, planned_start=date(2027, 1, 1), actual_start=None),
        ],
        TODAY,
    )
    assert [(d.code, d.slip_days, d.start_overdue, d.finish_overdue) for d in found] == [
        ("A30", 10, False, False),
        ("A20", 5, False, False),
        ("A40", 0, True, False),
        ("A50", -10, False, True),
    ]
    assert found[0].critical

from datetime import date

import pytest

from buildowl.calc.schedule import Calendar, CycleError, Link, LinkType, Task, schedule

MON = date(2027, 1, 4)


def test_calendar_skips_weekends_and_holidays() -> None:
    cal = Calendar(MON, holidays=[date(2027, 1, 6)])
    assert [cal.day(i) for i in range(4)] == [
        MON,
        date(2027, 1, 5),
        date(2027, 1, 7),
        date(2027, 1, 8),
    ]
    assert cal.day(4) == date(2027, 1, 11)  # after the weekend
    assert cal.index(date(2027, 1, 9)) == 4  # Saturday -> next Monday
    assert cal.index(date(2026, 12, 1)) == 0
    assert cal.workdays(MON, date(2027, 1, 10)) == 4
    saturday = Calendar(MON, work_saturday=True)
    assert saturday.day(5) == date(2027, 1, 9)
    with pytest.raises(ValueError):
        cal.day(-1)


def test_critical_path_forward_and_backward() -> None:
    tasks = [Task("A", 3), Task("B", 2), Task("C", 1), Task("D", 2), Task("M", 0), Task("E", 1)]
    links = [
        Link("A", "B"), Link("A", "C"), Link("B", "D"), Link("C", "D"), Link("D", "M"),
        Link("M", "E"),
    ]  # fmt: skip
    t = schedule(tasks, links, Calendar(MON))
    assert (t["A"].early_start, t["A"].early_finish) == (MON, date(2027, 1, 6))
    assert (t["B"].early_start, t["B"].early_finish) == (date(2027, 1, 7), date(2027, 1, 8))
    assert (t["D"].early_start, t["D"].early_finish) == (date(2027, 1, 11), date(2027, 1, 12))
    assert t["M"].early_start == t["M"].early_finish == date(2027, 1, 12)  # end of D's day
    assert t["E"].early_start == date(2027, 1, 13)
    start = schedule([Task("S", 0), Task("X", 1)], [Link("S", "X")], Calendar(MON))
    assert start["S"].early_finish == start["X"].early_start == MON
    assert t["C"].total_float == 1 and not t["C"].critical
    assert t["C"].late_start == date(2027, 1, 8)
    assert [k for k in "ABCDME" if t[k].critical] == ["A", "B", "D", "M", "E"]


def test_link_types_lags_and_constraints() -> None:
    tasks = [
        Task("A", 3),
        Task("S", 1),
        Task("F", 3),
        Task("L", 2),
        Task("N", 1, date(2027, 1, 16)),
    ]
    links = [
        Link("A", "S", LinkType.SS, 1),
        Link("A", "F", LinkType.FF, 2),
        Link("A", "L", LinkType.FS, -1),  # lead: overlaps the last day of A
    ]
    t = schedule(tasks, links, Calendar(MON))
    assert t["S"].early_start == date(2027, 1, 5)
    assert t["F"].early_finish == date(2027, 1, 8) and t["F"].early_start == date(2027, 1, 6)
    assert t["L"].early_start == date(2027, 1, 6)
    assert t["N"].early_start == date(2027, 1, 18)  # Saturday constraint -> Monday
    assert t["N"].critical  # it ends the project
    # late finish of A: min(FF: 10 - 2, FS-lead: 9 - 1 + 1, SS: 10 - 1 + 2, end 10) = index 8
    assert t["A"].total_float == 6 and t["A"].late_finish == date(2027, 1, 14)


def test_cycles_and_unknown_links_are_refused() -> None:
    tasks = [Task("A", 1), Task("B", 1), Task("C", 1)]
    with pytest.raises(CycleError) as error:
        schedule(tasks, [Link("A", "B"), Link("B", "C"), Link("C", "A")], Calendar(MON))
    assert set(error.value.nodes) == {"A", "B", "C"}
    with pytest.raises(CycleError):
        schedule(tasks, [Link("A", "A")], Calendar(MON))
    with pytest.raises(KeyError):
        schedule(tasks, [Link("A", "X")], Calendar(MON))
    assert schedule([], [], Calendar(MON)) == {}

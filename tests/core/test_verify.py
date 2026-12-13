from __future__ import annotations

from buildowl.core.verify import Report, compare


def _report(**kw: object) -> Report:
    base: dict[str, object] = {
        "revision": "0027", "head": "0027", "files": 2,
        "tables": {"core_user": [3, "a"], "core_audit_log": [10, "b"], "x_claim": [5, "c"]},
        "amounts": {"x_claim.gross": "100.00", "core_audit_log.n": "1.00"},
    }  # fmt: skip
    return Report(**(base | kw))  # type: ignore[arg-type]


def test_same_data_is_ok_and_server_logs_are_ignored() -> None:
    old = _report()
    new = _report(
        tables={"core_user": [3, "a"], "core_audit_log": [12, "z"], "x_claim": [5, "c"]},
        amounts={"x_claim.gross": "100.00", "core_audit_log.n": "9.00"},
    )
    assert compare(new, Report.from_json(old.to_json())).ok


def test_differences_are_listed() -> None:
    new = _report(
        revision="0026",
        tables={"core_user": [3, "a"], "core_audit_log": [10, "b"], "x_claim": [4, "d"]},
        amounts={"x_claim.gross": "90.00"},
        missing_files=["att/1"],
    )
    result = compare(new, _report())
    assert result.mismatches == [
        "revision 0027 != 0026",
        "table x_claim: 5 -> 4 rows",
        "total x_claim.gross: 100.00 -> 90.00",
    ]
    assert not result.ok


def test_behind_the_migration_head_is_not_ok() -> None:
    assert not _report(revision="0026").ok

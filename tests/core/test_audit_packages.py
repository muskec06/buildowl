from __future__ import annotations

from datetime import date

import pytest

from scripts.audit_packages import (
    ACCEPTED,
    Accepted,
    Finding,
    load_accepted,
    parse_pnpm,
    parse_python,
    problems,
)

TODAY = date(2026, 12, 23)
FLAW = Finding("python", "ornek", frozenset({"CVE-1", "GHSA-1"}), "2.0")
OK = Accepted("CVE-1", "ornek", "not used", date(2027, 1, 1))


def test_only_known_and_current_exceptions_pass() -> None:
    assert problems([], [], TODAY) == []
    assert problems([FLAW], [OK], TODAY) == []
    assert "fix: 2.0" in problems([FLAW], [], TODAY)[0]
    # An exception is for one package, until its date, and goes away with the finding.
    other = Accepted("CVE-1", "baska", "not used", OK.review)
    assert len(problems([FLAW], [other], TODAY)) == 2
    assert "reviewed by" in problems([FLAW], [OK], date(2027, 1, 2))[0]
    assert "no longer needed" in problems([], [OK], TODAY)[0]


def test_answers_of_the_tools() -> None:
    vuln = {"id": "PYSEC-1", "aliases": ["CVE-1"], "fix_versions": []}
    report = {"dependencies": [{"name": "a", "version": "1", "vulns": [vuln]}, {"name": "b"}]}
    assert parse_python(report) == [Finding("python", "a", frozenset({"PYSEC-1", "CVE-1"}), "")]
    advisory = {"id": 1, "module_name": "c", "github_advisory_id": "GHSA-2", "cves": ["CVE-2"],
                "patched_versions": ">=3"}  # fmt: skip
    found = parse_pnpm("apps/web", {"advisories": {"1": advisory}})
    assert found == [Finding("apps/web", "c", frozenset({"GHSA-2", "CVE-2"}), ">=3")]
    with pytest.raises(ValueError):  # e.g. the registry could not be reached
        parse_pnpm("apps/web", {"error": {"code": "ERR"}})


def test_the_file_is_valid() -> None:
    assert load_accepted(ACCEPTED.read_text(encoding="utf-8"))

"""Known vulnerabilities in the packages we ship (Python, web, mobile).

    uv run python scripts/audit_packages.py

Asks the public advisory databases (pip-audit, pnpm audit) about the locked production
packages. Fails on a finding that is not in scripts/accepted_vulnerabilities.toml, on an
exception past its review date and on one that is no longer needed."""

from __future__ import annotations

import json
import subprocess
import sys
import tomllib
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
ACCEPTED = ROOT / "scripts" / "accepted_vulnerabilities.toml"
WEB = ("apps/web", "apps/mobile")
PIP_AUDIT = "pip-audit==2.10.1"


@dataclass(frozen=True, slots=True)
class Finding:
    where: str
    package: str
    ids: frozenset[str]  # the same flaw has several names (CVE, GHSA, PYSEC)
    fixed_in: str


@dataclass(frozen=True, slots=True)
class Accepted:
    id: str
    package: str
    reason: str
    review: date  # decide again by then


def load_accepted(text: str) -> list[Accepted]:
    rows = [Accepted(**row) for row in tomllib.loads(text).get("accepted", [])]
    for row in rows:
        if not row.reason.strip():
            raise ValueError(f"{row.id}: an exception needs a reason")
    return rows


def problems(findings: Sequence[Finding], accepted: Sequence[Accepted], today: date) -> list[str]:
    out: list[str] = []
    used: set[str] = set()
    for f in findings:
        match = next((a for a in accepted if a.id in f.ids and a.package == f.package), None)
        if match is None:
            fix = f.fixed_in or "no fixed version yet"
            out.append(f"{f.where}: {f.package} {', '.join(sorted(f.ids))} (fix: {fix})")
            continue
        used.add(match.id)
        if today > match.review:
            out.append(f"{f.where}: {f.package} {match.id} was to be reviewed by {match.review}")
    out += [f"exception {a.id} ({a.package}) is no longer needed" for a in accepted
            if a.id not in used]  # fmt: skip
    return out


def parse_python(report: dict[str, Any]) -> list[Finding]:
    return [
        Finding("python", p["name"], frozenset([v["id"], *v["aliases"]]),
                ", ".join(v["fix_versions"]))
        for p in report["dependencies"] for v in p.get("vulns", [])
    ]  # fmt: skip


def parse_pnpm(where: str, report: dict[str, Any]) -> list[Finding]:
    if "advisories" not in report:  # an error answer must not look like a clean one
        raise ValueError(f"{where}: unexpected answer of pnpm audit: {str(report)[:300]}")
    return [
        Finding(where, a["module_name"],
                frozenset([a.get("github_advisory_id") or str(a["id"]), *a.get("cves", [])]),
                a.get("patched_versions", ""))
        for a in report["advisories"].values()
    ]  # fmt: skip


def _json(command: Sequence[str], cwd: Path, stdin: str | None = None) -> dict[str, Any]:
    """Both tools exit with 1 when they find something, so the answer decides, not the code."""
    done = subprocess.run(
        command, cwd=cwd, input=stdin, capture_output=True, text=True, timeout=300, check=False
    )
    try:
        return json.loads(done.stdout)
    except json.JSONDecodeError:
        raise SystemExit(f"{' '.join(command)}: {done.stderr[-2000:]}") from None


def scan_python() -> list[Finding]:
    locked = subprocess.run(
        ["uv", "export", "--quiet", "--locked", "--no-dev", "--no-emit-project",
         "--format", "requirements-txt"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout  # fmt: skip
    command = ["uvx", PIP_AUDIT, "-r", "/dev/stdin", "--disable-pip", "--require-hashes",
               "-f", "json"]  # fmt: skip
    return parse_python(_json(command, ROOT, locked))


def scan_pnpm(where: str) -> list[Finding]:
    return parse_pnpm(where, _json(["pnpm", "audit", "--prod", "--json"], ROOT / where))


def main() -> int:
    accepted = load_accepted(ACCEPTED.read_text(encoding="utf-8"))
    with ThreadPoolExecutor() as pool:
        python, web = pool.submit(scan_python), pool.map(scan_pnpm, WEB)
        findings = python.result() + [f for found in web for f in found]
    found = problems(findings, accepted, datetime.now(UTC).date())
    print("\n".join(found) or f"no new vulnerabilities ({len(findings)} accepted)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())

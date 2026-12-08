#!/usr/bin/env python3
"""Progress summary from docs/STATUS.md and git: raw data for reports (stdlib only)."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATUS = ROOT / "docs" / "STATUS.md"
ROW = re.compile(r"^\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|(?:\s*([^|]+?)\s*\|)?$")


def table_rows(text: str, heading: str) -> list[list[str]]:
    rows: list[list[str]] = []
    inside = False
    for line in text.splitlines():
        if line.startswith("## "):
            inside = line.startswith(heading)
            continue
        m = ROW.match(line) if inside else None
        if m and not set(m.group(1)) <= set("- ") and m.group(1) not in ("Faz", "Adım"):
            rows.append([g for g in m.groups() if g is not None])
    return rows


def main() -> None:
    text = STATUS.read_text(encoding="utf-8")
    for line in text.splitlines():
        if line.startswith("**"):
            print(line.replace("**", ""))

    phases = table_rows(text, "## Fazlar")
    done = sum(1 for r in phases if r[-1] == "tamam")
    print(f"\nFazlar: {done}/{len(phases)} tamam")
    for r in phases:
        if r[-1] in ("aktif", "yarım"):
            print(f"  aktif: Faz {r[0]} — {r[1]} ({r[2]} adım)")

    for heading in sorted({ln for ln in text.splitlines() if re.match(r"^## Faz \d+ ", ln)}):
        steps = table_rows(text, heading)
        counts: dict[str, int] = {}
        for s in steps:
            counts[s[-1]] = counts.get(s[-1], 0) + 1
        summary = ", ".join(f"{k}: {v}" for k, v in sorted(counts.items()))
        print(f"\n{heading[3:]}: {summary}")
        for s in steps:
            print(f"  [{s[-1]}] {s[0]}")

    log = subprocess.run(
        ["git", "log", "--oneline", "-10"], cwd=ROOT, capture_output=True, text=True, check=False
    )
    print("\nSon commitler:\n" + (log.stdout.strip() or "(git yok)"))


if __name__ == "__main__":
    main()

"""Consistency report of a database and its file store (`buildowl verify-restore`, D-131).

Used after a restore or a move to another server (docs/TASIMA.md): the migration revision,
row counts and fingerprints of every table, stored objects the database refers to but the
store lacks, and the total of every money column (numeric, 2 places) of every table, e.g.
`contract_claim.gross`. Compared with a backup manifest or with the report of the old server,
equal fingerprints mean the same data; the money totals are the figures a person checks.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import URL, make_url

from buildowl.core.backup import fingerprints, read_manifest, referenced_files
from buildowl.core.db import make_engine
from buildowl.core.storage import ObjectStore

__all__ = ["Report", "compare", "report"]

# Tables written by the running server itself (logs, ops alerts, sign-ins): left out of the
# fingerprint comparison, still counted.
VOLATILE = frozenset({"core_request_error", "core_audit_log", "core_notification"})


@dataclass(slots=True)
class Report:
    revision: str | None
    head: str | None
    tables: dict[str, list[Any]]  # table -> [rows, md5]
    files: int  # objects the database refers to
    missing_files: list[str] = field(default_factory=list[str])
    amounts: dict[str, str] = field(default_factory=dict[str, str])  # "table.column" -> total
    mismatches: list[str] = field(default_factory=list[str])  # filled by `compare`

    @property
    def ok(self) -> bool:
        return self.revision == self.head and not self.missing_files and not self.mismatches

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=1, ensure_ascii=False)

    @classmethod
    def from_json(cls, raw: str) -> Report:
        return cls(**json.loads(raw))


async def _amounts(url: URL) -> dict[str, str]:
    engine = make_engine(url.render_as_string(False))
    out: dict[str, str] = {}
    try:
        async with engine.connect() as conn:
            columns = await conn.execute(
                text(
                    "SELECT c.table_name, c.column_name FROM information_schema.columns c "
                    "JOIN information_schema.tables t ON t.table_schema = c.table_schema "
                    "AND t.table_name = c.table_name AND t.table_type = 'BASE TABLE' "
                    "WHERE c.table_schema = 'public' AND c.data_type = 'numeric' "
                    "AND c.numeric_scale = 2 ORDER BY 1, 2"
                )
            )
            for table, column in list(columns):
                quoted_t = '"' + str(table).replace('"', '""') + '"'
                quoted_c = '"' + str(column).replace('"', '""') + '"'
                total = (
                    await conn.execute(text(f"SELECT coalesce(sum({quoted_c}), 0) FROM {quoted_t}"))
                ).scalar()
                out[f"{table}.{column}"] = f"{Decimal(total or 0):.2f}"
    finally:
        await engine.dispose()
    return out


async def report(url: str | URL, store: ObjectStore | None, head: str | None) -> Report:
    db = make_url(url) if isinstance(url, str) else url
    revision, tables = await fingerprints(db)
    keys = [key for key, _ in await referenced_files(db)] if "core_attachment" in tables else []
    missing = [key for key in keys if store is not None and not await store.exists(key)]
    return Report(revision, head, tables, len(keys), missing, await _amounts(db))


def _rows(fingerprint: list[Any] | None) -> str:
    return "-" if fingerprint is None else str(fingerprint[0])


def compare(current: Report, reference: Report | Path) -> Report:
    """Note in `current.mismatches` every table and money total that differs from the
    reference: a report (old server) or a backup folder (its manifest has no totals)."""
    if isinstance(reference, Path):
        manifest = read_manifest(reference)
        ref_tables: dict[str, list[Any]] = manifest["tables"]
        ref_amounts: dict[str, str] | None = None
        if manifest.get("revision") != current.revision:
            current.mismatches.append(f"revision {manifest.get('revision')} != {current.revision}")
    else:
        ref_tables, ref_amounts = reference.tables, reference.amounts
        if reference.revision != current.revision:
            current.mismatches.append(f"revision {reference.revision} != {current.revision}")
    for name in sorted(set(ref_tables) | set(current.tables)):
        if name in VOLATILE:
            continue
        mine, theirs = current.tables.get(name), ref_tables.get(name)
        if mine != theirs:
            current.mismatches.append(f"table {name}: {_rows(theirs)} -> {_rows(mine)} rows")
    if ref_amounts is not None:
        for key in sorted(set(ref_amounts) | set(current.amounts)):
            if key.split(".", 1)[0] in VOLATILE:
                continue
            if ref_amounts.get(key) != current.amounts.get(key):
                current.mismatches.append(
                    f"total {key}: {ref_amounts.get(key)} -> {current.amounts.get(key)}"
                )
    return current

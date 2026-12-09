"""Approval rules from a TOML file (`buildowl approval-rules`), for installation (D-100).

    [[rule]]
    doc_type = "contract.claim"
    sequence = 1
    role = "approver"
    max_amount = "1000000.00"   # amounts are strings: Decimal, never float

Each document type named in the file has its rules replaced; other types keep theirs.
"""

from __future__ import annotations

import tomllib
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from typing import Any

from buildowl.core.approvals import RuleSpec

KEYS = {"doc_type", "sequence", "role", "min_amount", "max_amount"}


class RulesFileError(ValueError):
    pass


def _amount(value: Any, where: str) -> Decimal | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise RulesFileError(f'{where}: amounts are quoted strings, e.g. "1000000.00"')
    try:
        amount = Decimal(value)
    except InvalidOperation:
        raise RulesFileError(f"{where}: {value!r} is not an amount") from None
    if not amount.is_finite() or amount < 0 or amount != amount.quantize(Decimal("0.01")):
        raise RulesFileError(f"{where}: {value!r} must be ≥ 0 with at most 2 decimals")
    return amount


def parse_rules(text: str) -> dict[str, list[RuleSpec]]:
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise RulesFileError(f"invalid TOML: {exc}") from None
    raw_rules: Any = data.get("rule", [])
    if not isinstance(raw_rules, list) or not raw_rules:
        raise RulesFileError("no [[rule]] entries")
    rules: list[Any] = raw_rules  # pyright: ignore[reportUnknownVariableType]
    out: defaultdict[str, list[RuleSpec]] = defaultdict(list)
    for i, raw in enumerate(rules, start=1):
        where = f"rule {i}"
        if not isinstance(raw, dict):
            raise RulesFileError(f"{where}: not a table")
        entry: dict[str, Any] = raw  # pyright: ignore[reportUnknownVariableType]
        if unknown := set(entry) - KEYS:
            raise RulesFileError(f"{where}: unknown keys {sorted(unknown)}")
        doc_type, sequence, role = entry.get("doc_type"), entry.get("sequence"), entry.get("role")
        if not isinstance(doc_type, str) or not isinstance(role, str):
            raise RulesFileError(f"{where}: doc_type and role are required strings")
        if not isinstance(sequence, int) or isinstance(sequence, bool) or sequence < 1:
            raise RulesFileError(f"{where}: sequence must be a positive integer")
        out[doc_type].append(
            RuleSpec(
                sequence=sequence,
                role=role,
                min_amount=_amount(entry.get("min_amount"), where),
                max_amount=_amount(entry.get("max_amount"), where),
            )
        )
    return dict(out)

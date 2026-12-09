"""Text helpers for Turkish data (Excel names, units)."""

from __future__ import annotations

import re

_SPACES = re.compile(r"\s+")


def tr_upper(value: str) -> str:
    """Upper-case with Turkish i/ı rules ("Mekanik" -> "MEKANİK")."""
    return value.replace("i", "İ").replace("ı", "I").upper()


def normalize_key(value: object) -> str:
    """Comparable form of a header or name: trimmed, single spaces, Turkish upper-case."""
    return _SPACES.sub(" ", tr_upper(str(value).strip()))

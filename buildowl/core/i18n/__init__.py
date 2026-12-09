"""Server-side message catalogs (TR default, EN) for texts rendered outside the web app,
e.g. notification channels. The web app keeps its own catalogs; keys are shared."""

from __future__ import annotations

import json
from functools import cache
from importlib import resources
from typing import Any

LOCALES = ("tr", "en")
DEFAULT_LOCALE = "tr"


@cache
def catalog(locale: str) -> dict[str, str]:
    text = resources.files(__package__).joinpath(f"{locale}.json").read_text(encoding="utf-8")
    data: dict[str, str] = json.loads(text)
    return data


class _Missing(dict[str, Any]):
    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def translate(key: str, locale: str | None = None, **params: Any) -> str:
    """Text for `key` in `locale` (falls back to TR, then to the key itself)."""
    loc = locale if locale in LOCALES else DEFAULT_LOCALE
    template = catalog(loc).get(key) or catalog(DEFAULT_LOCALE).get(key) or key
    return template.format_map(_Missing(params))

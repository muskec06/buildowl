"""Server-side message catalogs (TR default, EN) for texts rendered outside the web app,
e.g. notification channels and Excel exports. The web app keeps its own catalogs; keys are
shared. A module may ship `<package>/i18n/<locale>.json`; it is merged over core's."""

from __future__ import annotations

import json
from functools import cache
from importlib import resources
from typing import Any

LOCALES = ("tr", "en")
DEFAULT_LOCALE = "tr"


def _read(package: str, *parts: str) -> dict[str, str]:
    res = resources.files(package).joinpath(*parts)
    if not res.is_file():
        return {}
    data: dict[str, str] = json.loads(res.read_text(encoding="utf-8"))
    return data


@cache
def _catalog(locale: str, packages: tuple[str, ...]) -> dict[str, str]:
    data = _read(__name__, f"{locale}.json")
    for package in packages:
        data |= _read(package, "i18n", f"{locale}.json")
    return data


def catalog(locale: str) -> dict[str, str]:
    from buildowl.core.registry import registry  # late: registry imports nothing from here

    packages = tuple(sorted(m.package for m in registry.modules.values() if m.package))
    return _catalog(locale, packages)


class _Missing(dict[str, Any]):
    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def translate(key: str, locale: str | None = None, **params: Any) -> str:
    """Text for `key` in `locale` (falls back to TR, then to the key itself)."""
    loc = locale if locale in LOCALES else DEFAULT_LOCALE
    template = catalog(loc).get(key) or catalog(DEFAULT_LOCALE).get(key) or key
    return template.format_map(_Missing(params))

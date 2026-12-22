"""Module registry: modules describe themselves with a Manifest; core reads everything from it.

Core never branches on a module name. A module package `buildowl.modules.<name>` exposes
`MANIFEST` in its `manifest.py`; optional `models.py` registers tables for Alembic.
"""

from __future__ import annotations

import datetime
import importlib
import importlib.util
import pkgutil
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from types import ModuleType
from typing import Any

NAME_RE = re.compile(r"^[a-z][a-z0-9_]{1,30}$")
PERMISSION_RE = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$")
DOC_PREFIX_RE = re.compile(r"^[A-Z]{2,5}$")
BASE_ROLES = ("viewer", "editor", "approver", "finance", "purchasing", "site", "admin")


class ManifestError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class Permission:
    """`<module>.<object>.<action>`; `roles` are base roles granted this permission by default."""

    name: str
    roles: tuple[str, ...] = ("admin",)


@dataclass(frozen=True, slots=True)
class MenuItem:
    key: str  # i18n key of the label
    path: str  # web route, e.g. /contract
    permission: str
    icon: str = ""  # icon name known to the web (Layout.tsx); a neutral one when empty
    order: int = 100
    group: str = ""  # i18n key of the heading the entry is listed under


@dataclass(frozen=True, slots=True)
class DocumentSummary:
    """One line about a document body. No amounts: they need their own permission."""

    subject: str | None = None  # e.g. contract number or description
    party: str | None = None
    date: datetime.date | None = None


@dataclass(frozen=True, slots=True)
class DocumentType:
    """A document kind with status, number series and history (core/documents).

    `table` is the module table holding the document body; approved/cancelled rows of it
    are write-protected. Permissions default to `<code>.write` / `<code>.approve`."""

    code: str  # e.g. contract.claim
    prefix: str  # number series prefix, e.g. HKD -> HKD-2026-0001
    label_key: str
    table: str = ""
    write_permission: str = ""
    approve_permission: str = ""
    web_path: str = ""  # web screen of one document, e.g. /contract/claims/{entity_id}
    # "module:function" (session, ctx, entity ids) -> {entity id: DocumentSummary}: what an
    # approver must see to know which document this is (approval inbox).
    describe: str = ""
    # False: submitted without an amount, so its approval rules cannot have limits.
    has_amount: bool = True

    @property
    def write(self) -> str:
        return self.write_permission or f"{self.code}.write"

    @property
    def approve(self) -> str:
        return self.approve_permission or f"{self.code}.approve"

    @property
    def events(self) -> tuple[str, ...]:
        return tuple(f"{self.code}.{e}" for e in DOCUMENT_EVENTS)


DOCUMENT_EVENTS = ("submitted", "approved", "returned", "cancelled")


@dataclass(frozen=True, slots=True)
class DashboardWidget:
    """A dashboard tile. The web registers a component under `key` (D-097).

    `roles`: base roles that show it in their default layout; empty = everyone who may
    see it. `size`: "half" or "full" grid width; `order` sorts across modules."""

    key: str
    permission: str
    order: int = 100
    size: str = "half"
    roles: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class AssistantTool:
    """Read-only function the assistant (and the API) may call with the caller's rights.

    `handler(session, ctx, args: input_model) -> output_model`; models are pydantic classes
    given as "package.module:Class" (D-082)."""

    name: str
    description_key: str
    permission: str
    handler: str  # "package.module:function", resolved lazily
    input_model: str = ""
    output_model: str = ""
    web_path: str = ""  # screen that shows the same figures (link in the assistant's answer)


@dataclass(frozen=True, slots=True)
class Subscription:
    event: str
    handler: str  # "package.module:function", resolved lazily


@dataclass(frozen=True, slots=True)
class Provider:
    """A named read service another module asks for without importing this one (D-103).

    `name` is `<consumer module>.<what>` (e.g. contract.payments); every enabled module that
    provides it answers `handler(session, ctx, **kwargs)` (core/providers.gather)."""

    name: str
    handler: str  # "package.module:function", resolved lazily


@dataclass(frozen=True, slots=True)
class Attachable:
    """A module record files can be attached to without a document or project (D-109).

    `kind` is `<module>.<record>`; reading/attaching needs `read`/`write`; `owner` is
    "package.module:function", `async def f(session, ctx, entity_id) -> project_id | None`,
    raising NotFound when the record is missing or belongs to another org. `managed` files
    are removed only by their module (files.delete(by_owner=True)), never via /api/v1/files,
    because the module's record points at them."""

    kind: str
    read: str
    write: str
    owner: str
    managed: bool = False


SETTING_KINDS = ("bool", "int", "decimal", "rate", "codes")
_CODE_LIST = re.compile(r"^[a-z][a-z0-9_]{0,31}(,[a-z][a-z0-9_]{0,31})*$")
_PLAIN = re.compile(r"^\d{1,12}(\.\d{1,6})?$")


@dataclass(frozen=True, slots=True)
class Setting:
    """A `core_parameter` an administrator may change (admin settings screen, D-159).

    `rate` is a fraction shown as a percentage. The web label is `setting.<key>`, its
    explanation `setting.<key>.hint`. `project`: a project may have its own value."""

    key: str
    kind: str
    default: str
    minimum: str = "0"
    maximum: str = ""
    project: bool = False

    def canonical(self, text: str) -> str:
        """The stored form of a value; ValueError when it is not allowed."""
        raw = text.strip()
        if self.kind == "bool":
            if raw.lower() in {"1", "true", "yes", "on", "evet"}:
                return "1"
            if raw.lower() in {"0", "false", "no", "off", "hayır"}:
                return "0"
            raise ValueError(f"{self.key}: not a switch")
        if self.kind == "codes":
            codes = ",".join(dict.fromkeys(c.strip() for c in raw.split(",") if c.strip()))
            if len(codes) > 500 or not _CODE_LIST.match(codes):
                raise ValueError(f"{self.key}: not a list of codes")
            return codes
        if not _PLAIN.match(raw) or (self.kind == "int" and "." in raw):
            raise ValueError(f"{self.key}: not a number")
        try:
            value = Decimal(raw)
        except InvalidOperation:  # pragma: no cover - excluded by the pattern
            raise ValueError(f"{self.key}: not a number") from None
        top = self.maximum or ("1" if self.kind == "rate" else "")
        if value < Decimal(self.minimum) or (top and value > Decimal(top)):
            raise ValueError(f"{self.key}: out of range")
        return raw


@dataclass(frozen=True, slots=True)
class Manifest:
    name: str
    version: str
    label_key: str
    permissions: tuple[Permission, ...] = ()
    menu: tuple[MenuItem, ...] = ()
    document_types: tuple[DocumentType, ...] = ()
    widgets: tuple[DashboardWidget, ...] = ()
    assistant_tools: tuple[AssistantTool, ...] = ()
    publishes: tuple[str, ...] = ()
    subscriptions: tuple[Subscription, ...] = ()
    provides: tuple[Provider, ...] = ()
    attachables: tuple[Attachable, ...] = ()
    settings: tuple[Setting, ...] = ()
    router: str = ""  # "package.module:router" (FastAPI APIRouter), mounted when enabled
    package: str = field(default="", compare=False)

    def validate(self) -> None:
        if not NAME_RE.match(self.name):
            raise ManifestError(f"invalid module name {self.name!r}")
        prefix = f"{self.name}."
        names = [p.name for p in self.permissions]
        if len(set(names)) != len(names):
            raise ManifestError(f"{self.name}: duplicate permission")
        for p in self.permissions:
            if not PERMISSION_RE.match(p.name) or not p.name.startswith(prefix):
                raise ManifestError(
                    f"{self.name}: permission {p.name!r} must start with {prefix!r}"
                )
            unknown = set(p.roles) - set(BASE_ROLES)
            if unknown:
                raise ManifestError(f"{self.name}: unknown roles {sorted(unknown)} in {p.name}")
        declared = set(names)
        guarded = [m.permission for m in self.menu]
        guarded += [w.permission for w in self.widgets]
        guarded += [t.permission for t in self.assistant_tools]
        for perm in guarded:
            if perm not in declared:
                raise ManifestError(f"{self.name}: undeclared permission {perm!r}")
        for w in self.widgets:
            if not w.key.startswith(prefix) or w.size not in ("half", "full"):
                raise ManifestError(f"{self.name}: invalid widget {w.key!r}")
            unknown = set(w.roles) - set(BASE_ROLES)
            if unknown:
                raise ManifestError(f"{self.name}: unknown roles {sorted(unknown)} in {w.key}")
        for t in self.assistant_tools:
            if not t.name.startswith(prefix) or not (t.input_model and t.output_model):
                raise ManifestError(f"{self.name}: tool {t.name!r} needs prefix and models")
        for d in self.document_types:
            if not d.code.startswith(prefix) or not DOC_PREFIX_RE.match(d.prefix):
                raise ManifestError(f"{self.name}: invalid document type {d.code!r}/{d.prefix!r}")
            for perm in (d.write, d.approve):
                if perm not in declared:
                    raise ManifestError(f"{self.name}: {d.code} needs permission {perm!r}")
            if d.table and not d.table.startswith(f"{self.name}_"):
                raise ManifestError(f"{self.name}: {d.code} table must start with {self.name}_")
        for e in self.publishes:
            if not PERMISSION_RE.match(e):
                raise ManifestError(f"{self.name}: invalid event name {e!r}")
        for p in self.provides:
            if not PERMISSION_RE.match(p.name) or ":" not in p.handler:
                raise ManifestError(f"{self.name}: invalid provider {p.name!r}")
        for a in self.attachables:
            if not a.kind.startswith(prefix) or ":" not in a.owner:
                raise ManifestError(f"{self.name}: invalid attachable {a.kind!r}")
            for perm in (a.read, a.write):
                if perm not in declared:
                    raise ManifestError(f"{self.name}: {a.kind} needs permission {perm!r}")
        for s in self.settings:
            if not PERMISSION_RE.match(s.key) or s.kind not in SETTING_KINDS:
                raise ManifestError(f"{self.name}: invalid setting {s.key!r}")
            try:
                s.canonical(s.default)
            except ValueError as error:
                raise ManifestError(f"{self.name}: default of {error}") from None


def resolve(target: str) -> Any:
    """Resolve "package.module:attr" to the object."""
    module_name, _, attr = target.partition(":")
    if not attr:
        raise ManifestError(f"handler must look like 'pkg.mod:func', got {target!r}")
    return getattr(importlib.import_module(module_name), attr)


class Registry:
    def __init__(self) -> None:
        self._modules: dict[str, Manifest] = {}

    def register(self, manifest: Manifest) -> None:
        manifest.validate()
        if manifest.name in self._modules:
            raise ManifestError(f"module {manifest.name!r} registered twice")
        taken_codes = {d.code for m in self._modules.values() for d in m.document_types}
        taken_prefixes = {d.prefix for m in self._modules.values() for d in m.document_types}
        for d in manifest.document_types:
            if d.code in taken_codes or d.prefix in taken_prefixes:
                raise ManifestError(f"document type {d.code!r}/{d.prefix!r} already registered")
        taken_keys = {s.key for m in self._modules.values() for s in m.settings}
        if clash := taken_keys & {s.key for s in manifest.settings}:
            raise ManifestError(f"settings {sorted(clash)} already registered")
        self._modules[manifest.name] = manifest

    def discover(self, package: str = "buildowl.modules") -> list[str]:
        """Import `<package>.<name>.manifest` for every subpackage and register its MANIFEST."""
        root = importlib.import_module(package)
        found: list[str] = []
        for info in sorted(pkgutil.iter_modules(root.__path__), key=lambda i: i.name):
            if not info.ispkg or info.name.startswith("_"):
                continue
            mod: ModuleType = importlib.import_module(f"{package}.{info.name}.manifest")
            manifest: Manifest = mod.MANIFEST
            if manifest.name != info.name:
                raise ManifestError(f"package {info.name!r} declares module {manifest.name!r}")
            object.__setattr__(manifest, "package", f"{package}.{info.name}")
            self.register(manifest)
            found.append(info.name)
        self.validate_events()
        return found

    def validate_events(self) -> None:
        published = {e for m in self._modules.values() for e in m.publishes}
        published |= {e for m in self._modules.values() for d in m.document_types for e in d.events}
        for m in self._modules.values():
            for s in m.subscriptions:
                if s.event not in published:
                    raise ManifestError(f"{m.name}: subscribes to unknown event {s.event!r}")

    def import_models(self) -> None:
        """Import each module's models.py so its tables join Base.metadata (Alembic)."""
        for m in self._modules.values():
            if m.package and importlib.util.find_spec(f"{m.package}.models") is not None:
                importlib.import_module(f"{m.package}.models")

    @property
    def modules(self) -> Mapping[str, Manifest]:
        return dict(self._modules)

    def get(self, name: str) -> Manifest:
        return self._modules[name]

    def _enabled(self, enabled: Iterable[str] | None) -> list[Manifest]:
        names = set(self._modules) if enabled is None else set(enabled)
        return [m for n, m in sorted(self._modules.items()) if n in names]

    def permissions(self, enabled: Iterable[str] | None = None) -> list[Permission]:
        return [p for m in self._enabled(enabled) for p in m.permissions]

    def default_grants(self, enabled: Iterable[str] | None = None) -> dict[str, set[str]]:
        """Base role code -> permission names granted by manifests."""
        grants: dict[str, set[str]] = {r: set() for r in BASE_ROLES}
        for p in self.permissions(enabled):
            for role in p.roles:
                grants[role].add(p.name)
        return grants

    def menu(self, enabled: Iterable[str], granted: Iterable[str]) -> list[MenuItem]:
        allowed = set(granted)
        items = [i for m in self._enabled(enabled) for i in m.menu if i.permission in allowed]
        return sorted(items, key=lambda i: (i.order, i.key))

    def document_types(self, enabled: Iterable[str] | None = None) -> list[DocumentType]:
        return [d for m in self._enabled(enabled) for d in m.document_types]

    def document_type(self, code: str) -> DocumentType:
        for m in self._modules.values():
            for d in m.document_types:
                if d.code == code:
                    return d
        raise ManifestError(f"unknown document type {code!r}")

    def guarded_tables(self) -> dict[str, str]:
        """Module table name -> document type code, for write protection."""
        return {
            d.table: d.code for m in self._modules.values() for d in m.document_types if d.table
        }

    def assistant_tools(
        self, enabled: Iterable[str], granted: Iterable[str]
    ) -> list[AssistantTool]:
        allowed = set(granted)
        return [
            t for m in self._enabled(enabled) for t in m.assistant_tools if t.permission in allowed
        ]

    def subscriptions(self, enabled: Iterable[str] | None = None) -> list[Subscription]:
        return [s for m in self._enabled(enabled) for s in m.subscriptions]

    def attachable(self, kind: str, enabled: Iterable[str] | None = None) -> Attachable | None:
        return next((a for m in self._enabled(enabled) for a in m.attachables if a.kind == kind),
                    None)  # fmt: skip

    def settings(self, enabled: Iterable[str] | None = None) -> list[tuple[str, Setting]]:
        """(module name, setting) of the enabled modules."""
        return [(m.name, s) for m in self._enabled(enabled) for s in m.settings]

    def providers(self, name: str, enabled: Iterable[str] | None = None) -> list[Provider]:
        return [p for m in self._enabled(enabled) for p in m.provides if p.name == name]


registry = Registry()

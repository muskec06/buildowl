"""`buildowl new-module <name>`: generate a module skeleton that follows docs/MODULE_GUIDE.md."""

from __future__ import annotations

from pathlib import Path

from buildowl.core.registry import NAME_RE, ManifestError

TEMPLATES: dict[str, str] = {
    "__init__.py": '"""{name} module."""\n',
    "manifest.py": '''"""{name} module manifest: everything core needs to know about this module."""

from buildowl.core.registry import Manifest, MenuItem, Permission

MANIFEST = Manifest(
    name="{name}",
    version="0.1.0",
    label_key="{name}.title",
    permissions=(
        Permission("{name}.read", roles=("viewer", "editor", "approver", "admin")),
        Permission("{name}.write", roles=("editor", "admin")),
    ),
    menu=(MenuItem(key="{name}.menu", path="/{name}", permission="{name}.read"),),
)
''',
    "models.py": '''"""{name} tables: OrgScoped + Base; table names start with `{name}_`."""
''',
    "schemas.py": '"""{name} pydantic schemas (API input/output)."""\n',
    "service.py": '''"""{name} service: other modules call only this; permission checks here."""
''',
    "api.py": '"""{name} HTTP endpoints under /api/v1/{name}/."""\n',
    "events.py": '''"""Event names published by {name} (list them in MANIFEST.publishes)."""
''',
    "tests/__init__.py": "",
    "tests/test_manifest.py": """from buildowl.core.registry import Registry
from {package}.{name}.manifest import MANIFEST


def test_manifest_is_valid() -> None:
    Registry().register(MANIFEST)
    assert MANIFEST.name == "{name}"
""",
}


def create_module(name: str, modules_dir: Path, package: str = "buildowl.modules") -> list[Path]:
    if not NAME_RE.match(name):
        raise ManifestError(f"invalid module name {name!r} (lowercase letters, digits, _)")
    target = modules_dir / name
    if target.exists():
        raise ManifestError(f"module {name!r} already exists at {target}")
    created: list[Path] = []
    for rel, template in TEMPLATES.items():
        path = target / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(template.format(name=name, package=package), encoding="utf-8")
        created.append(path)
    return created

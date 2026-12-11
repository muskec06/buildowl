from __future__ import annotations

import sys
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from buildowl.core.boundaries import check
from buildowl.core.events import Event, EventBus
from buildowl.core.modules import load_modules
from buildowl.core.registry import (
    DocumentType,
    Manifest,
    ManifestError,
    MenuItem,
    Permission,
    Registry,
    Subscription,
)
from buildowl.core.scaffold import create_module

REPO_SRC = Path(__file__).resolve().parents[2]


@pytest.fixture
def tmp_package(tmp_path: Path) -> Iterator[tuple[str, Path]]:
    """A throwaway `tmpmods_<id>` package on sys.path to generate modules into."""
    name = f"tmpmods_{uuid.uuid4().hex[:8]}"
    pkg = tmp_path / name
    pkg.mkdir()
    (pkg / "__init__.py").write_text("")
    sys.path.insert(0, str(tmp_path))
    yield name, pkg
    sys.path.remove(str(tmp_path))
    for mod in [m for m in sys.modules if m.startswith(name)]:
        del sys.modules[mod]


def test_generated_module_registers(tmp_package: tuple[str, Path]) -> None:
    name, pkg = tmp_package
    files = create_module("sample", pkg, package=name)
    assert {f.name for f in files} >= {"manifest.py", "models.py", "service.py", "events.py"}
    reg, bus = Registry(), EventBus()
    load_modules(reg, bus, package=name)
    assert list(reg.modules) == ["sample"]
    assert reg.get("sample").package == f"{name}.sample"
    grants = reg.default_grants()
    assert "sample.read" in grants["viewer"] and "sample.write" not in grants["viewer"]
    menu = reg.menu(enabled={"sample"}, granted={"sample.read"})
    assert [m.path for m in menu] == ["/sample"]
    assert reg.menu(enabled=set(), granted={"sample.read"}) == []  # disabled module hidden
    assert reg.menu(enabled={"sample"}, granted=set()) == []  # no permission


def test_generated_module_tests_pass(tmp_package: tuple[str, Path]) -> None:
    name, pkg = tmp_package
    create_module("sample", pkg, package=name)
    assert (
        pytest.main(
            [
                "-q",
                "-p",
                "no:cacheprovider",
                "-o",
                "asyncio_default_fixture_loop_scope=function",
                str(pkg / "sample" / "tests"),
            ]
        )
        == 0
    )


def test_create_module_rejects_bad_or_existing(tmp_path: Path) -> None:
    with pytest.raises(ManifestError):
        create_module("Bad-Name", tmp_path)
    create_module("ok", tmp_path)
    with pytest.raises(ManifestError):
        create_module("ok", tmp_path)


def test_valid_manifest_baseline() -> None:
    Registry().register(
        Manifest(
            "xx",
            "1",
            "xx",
            permissions=(
                Permission("xx.read"),
                Permission("xx.doc.write"),
                Permission("xx.doc.approve"),
            ),
            menu=(MenuItem("k", "/xx", "xx.read"),),
            document_types=(DocumentType("xx.doc", "HK", "k"),),
        )
    )


@pytest.mark.parametrize(
    "manifest",
    [
        Manifest("xx", "1", "xx", permissions=(Permission("other.read"),)),
        Manifest("xx", "1", "xx", permissions=(Permission("xx.read", roles=("boss",)),)),
        Manifest("xx", "1", "xx", menu=(MenuItem("k", "/xx", "xx.read"),)),
        Manifest("xx", "1", "xx", document_types=(DocumentType("xx.doc", "hk", "k"),)),
        Manifest("Xx", "1", "xx"),
    ],
)
def test_invalid_manifests(manifest: Manifest) -> None:
    with pytest.raises(ManifestError):
        Registry().register(manifest)


def test_document_type_needs_declared_permissions() -> None:
    with pytest.raises(ManifestError, match="needs permission"):
        Registry().register(
            Manifest("zz", "1", "zz", document_types=(DocumentType("zz.doc", "ZZ", "k"),))
        )


def test_duplicate_document_prefix_rejected() -> None:
    reg = Registry()
    reg.register(
        Manifest(
            "aa",
            "1",
            "aa",
            permissions=(Permission("aa.doc.write"), Permission("aa.doc.approve")),
            document_types=(DocumentType("aa.doc", "HKD", "k"),),
        )
    )
    with pytest.raises(ManifestError):
        reg.register(
            Manifest(
                "bb",
                "1",
                "bb",
                permissions=(Permission("bb.doc.write"), Permission("bb.doc.approve")),
                document_types=(DocumentType("bb.doc", "HKD", "k"),),
            )
        )


def test_subscription_to_unknown_event_rejected() -> None:
    reg = Registry()
    reg.register(Manifest("aa", "1", "aa", subscriptions=(Subscription("claim.approved", "m:f"),)))
    with pytest.raises(ManifestError):
        reg.validate_events()


async def test_event_bus_respects_enabled_modules() -> None:
    bus = EventBus()
    calls: list[str] = []

    async def core_handler(event: Event, _session: Any) -> None:
        calls.append(f"core:{event.name}")

    async def module_handler(event: Event, _session: Any) -> None:
        calls.append(f"finance:{event.payload['n']}")

    bus.subscribe("claim.approved", core_handler)
    bus.subscribe("claim.approved", module_handler, module="finance")
    event = Event("claim.approved", org_id=uuid.uuid4(), payload={"n": 1})
    await bus.publish(event, session=None, enabled=set())  # type: ignore[arg-type]
    await bus.publish(event, session=None, enabled={"finance"})  # type: ignore[arg-type]
    assert calls == ["core:claim.approved", "core:claim.approved", "finance:1"]
    assert event.occurred_at.tzinfo is not None


def test_repository_has_no_boundary_violations() -> None:
    assert [str(v) for v in check(REPO_SRC)] == []


def test_boundary_violations_are_caught(tmp_path: Path) -> None:
    files = {
        "pkg/__init__.py": "",
        "pkg/calc/__init__.py": "from pkg.core import x\n",
        "pkg/core/__init__.py": "import pkg.modules.a\n",
        "pkg/modules/__init__.py": "",
        "pkg/modules/a/__init__.py": (
            "from pkg.core import ok\nfrom pkg.calc import ok2\nfrom . import own\n"
        ),
        "pkg/modules/a/service.py": "from pkg.modules.b import service\nfrom ..b import models\n",
        "pkg/modules/a/api.py": "from pkg.modules import b\nfrom pkg.modules.a import service\n",
        "pkg/modules/b/__init__.py": "",
    }
    for rel, src in files.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(src)
    found = {(v.file, v.imported) for v in check(tmp_path, package="pkg")}
    assert found == {
        ("pkg/calc/__init__.py", "pkg.core"),
        ("pkg/calc/__init__.py", "pkg.core.x"),
        ("pkg/core/__init__.py", "pkg.modules.a"),
        ("pkg/modules/a/service.py", "pkg.modules.b"),
        ("pkg/modules/a/service.py", "pkg.modules.b.service"),
        ("pkg/modules/a/service.py", "pkg.modules.b.models"),
        ("pkg/modules/a/api.py", "pkg.modules.b"),
    }


def test_providers_are_validated_and_filtered_by_enabled_modules() -> None:
    from buildowl.core.registry import Provider

    reg = Registry()
    with pytest.raises(ManifestError):
        reg.register(Manifest("aa", "1", "aa.t", provides=(Provider("Bad Name", "x:y"),)))
    reg.register(Manifest("aa", "1", "aa.t", provides=(Provider("b.items", "pkg.a:items"),)))
    reg.register(Manifest("cc", "1", "cc.t", provides=(Provider("b.items", "pkg.c:items"),)))
    assert [p.handler for p in reg.providers("b.items")] == ["pkg.a:items", "pkg.c:items"]
    assert [p.handler for p in reg.providers("b.items", {"cc"})] == ["pkg.c:items"]
    assert reg.providers("b.other") == []


def test_attachables_are_validated_and_filtered_by_enabled_modules() -> None:
    from buildowl.core.registry import Attachable

    perms = (Permission("aa.read", roles=("viewer",)),)

    def manifest(kind: str, write: str) -> Manifest:
        return Manifest(
            "aa", "1", "aa.t", permissions=perms,
            attachables=(Attachable(kind, "aa.read", write, "p:f"),),
        )  # fmt: skip

    reg = Registry()
    with pytest.raises(ManifestError):  # undeclared permission
        reg.register(manifest("aa.doc", "aa.write"))
    with pytest.raises(ManifestError):  # kind outside the module
        reg.register(manifest("bb.doc", "aa.read"))
    reg.register(manifest("aa.doc", "aa.read"))
    assert reg.attachable("aa.doc") is not None
    assert reg.attachable("aa.doc", set()) is None

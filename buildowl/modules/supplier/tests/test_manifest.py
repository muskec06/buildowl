from buildowl.core.registry import Registry
from buildowl.modules.supplier.manifest import MANIFEST


def test_manifest_is_valid() -> None:
    Registry().register(MANIFEST)
    assert MANIFEST.name == "supplier"

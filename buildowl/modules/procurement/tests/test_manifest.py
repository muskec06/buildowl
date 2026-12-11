from buildowl.core.registry import Registry
from buildowl.modules.procurement.manifest import MANIFEST


def test_manifest_is_valid() -> None:
    Registry().register(MANIFEST)
    assert MANIFEST.name == "procurement"

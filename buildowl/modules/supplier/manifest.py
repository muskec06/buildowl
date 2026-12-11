"""supplier module manifest: everything core needs to know about this module."""

from buildowl.core.registry import Manifest, MenuItem, Permission

MANIFEST = Manifest(
    name="supplier",
    version="0.1.0",
    label_key="supplier.title",
    permissions=(
        Permission(
            "supplier.read",
            roles=("viewer", "editor", "approver", "finance", "purchasing", "admin"),
        ),
        Permission("supplier.write", roles=("editor", "finance", "purchasing", "admin")),
    ),
    menu=(MenuItem(key="supplier.menu", path="/supplier", permission="supplier.read", order=30),),
    router="buildowl.modules.supplier.api:router",
)

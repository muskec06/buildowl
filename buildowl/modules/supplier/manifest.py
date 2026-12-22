"""supplier module manifest: everything core needs to know about this module."""

from buildowl.core.registry import Attachable, Manifest, MenuItem, Permission, Setting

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
        # Who works with a firm on site or buys from it scores its performance.
        Permission("supplier.evaluate", roles=("editor", "approver", "purchasing", "admin")),
    ),
    menu=(
        MenuItem(
            key="supplier.menu",
            path="/supplier",
            permission="supplier.read",
            order=30,
            icon="building",
            group="menu.group.purchasing",
        ),
    ),
    attachables=(
        Attachable(
            "supplier.document",
            read="supplier.read",
            write="supplier.write",
            owner="buildowl.modules.supplier.service:document_owner",
        ),
    ),
    settings=(Setting("supplier.criteria", "codes", "quality,time,price,communication"),),
    router="buildowl.modules.supplier.api:router",
)

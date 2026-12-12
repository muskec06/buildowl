"""site module manifest: everything core needs to know about this module."""

from buildowl.core.registry import Attachable, Manifest, MenuItem, Permission

MANIFEST = Manifest(
    name="site",
    version="0.1.0",
    label_key="site.title",
    permissions=(
        Permission(
            "site.read",
            roles=("viewer", "editor", "approver", "finance", "purchasing", "site", "admin"),
        ),
        Permission("site.photo.upload", roles=("site", "editor", "admin")),
        # Edit or delete anyone's photo; uploaders always manage their own.
        Permission("site.photo.manage", roles=("editor", "admin")),
    ),
    menu=(MenuItem(key="site.menu", path="/site/photos", permission="site.read", order=32),),
    attachables=(
        Attachable(
            "site.photo",
            read="site.read",
            write="site.photo.upload",
            owner="buildowl.modules.site.service:photo_owner",
            managed=True,
        ),
    ),
    router="buildowl.modules.site.api:router",
)

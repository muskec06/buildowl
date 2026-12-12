"""schedule module manifest: everything core needs to know about this module."""

from buildowl.core.registry import DashboardWidget, Manifest, MenuItem, Permission

MANIFEST = Manifest(
    name="schedule",
    version="0.1.0",
    label_key="schedule.title",
    permissions=(
        Permission(
            "schedule.read",
            roles=("viewer", "editor", "approver", "finance", "purchasing", "site", "admin"),
        ),
        Permission("schedule.write", roles=("editor", "admin")),
    ),
    menu=(MenuItem(key="schedule.menu", path="/schedule", permission="schedule.read", order=36),),
    widgets=(DashboardWidget("schedule.curve", "schedule.read", order=57, size="full"),),
    router="buildowl.modules.schedule.api:router",
)

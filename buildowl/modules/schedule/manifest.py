"""schedule module manifest: everything core needs to know about this module."""

from buildowl.core.registry import (
    AssistantTool,
    DashboardWidget,
    Manifest,
    MenuItem,
    Permission,
    Provider,
    Setting,
)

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
    menu=(
        MenuItem(
            key="schedule.menu",
            path="/schedule",
            permission="schedule.read",
            order=36,
            icon="calendar",
            group="menu.group.site",
        ),
    ),
    widgets=(DashboardWidget("schedule.curve", "schedule.read", order=57, size="full"),),
    assistant_tools=(
        AssistantTool(
            name="schedule.delays",
            description_key="schedule.tool.delays",
            permission="schedule.read",
            handler="buildowl.modules.schedule.delays:project_delays",
            input_model="buildowl.modules.schedule.schemas:DelaysQuery",
            output_model="buildowl.modules.schedule.schemas:DelaysOut",
            web_path="/schedule",
        ),
    ),
    provides=(Provider("core.project_overview", "buildowl.modules.schedule.curve:overview"),),
    settings=(Setting("schedule.delay_threshold", "decimal", "5", maximum="100", project=True),),
    router="buildowl.modules.schedule.api:router",
)

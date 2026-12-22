"""site module manifest: everything core needs to know about this module."""

from buildowl.core.registry import (
    AssistantTool,
    Attachable,
    DashboardWidget,
    DocumentType,
    Manifest,
    MenuItem,
    Permission,
    Provider,
    Subscription,
)
from buildowl.modules.site import events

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
        Permission("site.daily_report.write", roles=("site", "editor", "admin")),
        Permission("site.daily_report.approve", roles=("approver", "admin")),
        # Punch list: record and report fixes / check, close, send back and reopen.
        Permission("site.punch.write", roles=("site", "editor", "admin")),
        Permission("site.punch.close", roles=("editor", "approver", "admin")),
    ),
    document_types=(
        DocumentType(
            code="site.daily_report",
            describe="buildowl.modules.site.describe:daily_report",
            prefix="GNR",
            label_key="site.doc.daily_report",
            table="site_daily_report",
            web_path="/site/reports/{entity_id}",
            has_amount=False,
        ),
    ),
    menu=(
        MenuItem(
            key="site.menu",
            path="/site/photos",
            permission="site.read",
            order=32,
            icon="camera",
            group="menu.group.site",
        ),
        MenuItem(
            key="site.menu.reports",
            path="/site/reports",
            permission="site.read",
            order=33,
            icon="clipboard",
            group="menu.group.site",
        ),
        MenuItem(
            key="site.menu.progress",
            path="/site/progress",
            permission="site.read",
            order=34,
            icon="trending-up",
            group="menu.group.site",
        ),
        MenuItem(
            key="site.menu.punch",
            path="/site/punch",
            permission="site.read",
            order=35,
            icon="clipboard-x",
            group="menu.group.site",
        ),
    ),
    widgets=(DashboardWidget("site.progress", "site.read", order=58),),
    attachables=(
        Attachable(
            "site.photo",
            read="site.read",
            write="site.photo.upload",
            owner="buildowl.modules.site.service:photo_owner",
            managed=True,
        ),
    ),
    publishes=(events.PROGRESS_RECORDED,),
    subscriptions=(
        Subscription(
            "site.daily_report.approved", "buildowl.modules.site.service:on_report_approved"
        ),
    ),
    provides=(
        Provider("schedule.actual_progress", "buildowl.modules.site.progress:actual_progress"),
    ),
    assistant_tools=(
        AssistantTool(
            name="site.progress",
            description_key="site.tool.progress",
            permission="site.read",
            handler="buildowl.modules.site.api:progress_tool",
            input_model="buildowl.modules.site.schemas:ProgressQuery",
            output_model="buildowl.modules.site.schemas:ProgressSummaryOut",
            web_path="/site/progress",
        ),
    ),
    router="buildowl.modules.site.api:router",
)

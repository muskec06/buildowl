"""assistant module manifest: everything core needs to know about this module.

The assistant (PROJECT.md section 10) reads only through the read-only tools other modules
declare in their manifests; it owns no business data. It stays off until the org parameter
`assistant.enabled` is "1" (D-132)."""

from buildowl.core.registry import AssistantTool, Manifest, Permission, Setting

_SCREENS = "buildowl.modules.assistant.screens"

MANIFEST = Manifest(
    name="assistant",
    version="0.1.0",
    label_key="assistant.title",
    permissions=(
        Permission("assistant.use", roles=("viewer", "editor", "approver", "finance", "admin")),
    ),
    assistant_tools=(
        AssistantTool(
            name="assistant.screens",
            description_key="assistant.tool.screens",
            permission="assistant.use",
            handler=f"{_SCREENS}:screens",
            input_model=f"{_SCREENS}:ScreensQuery",
            output_model=f"{_SCREENS}:ScreensOut",
            web_path="/",
        ),
    ),
    settings=(
        Setting("assistant.enabled", "bool", "0"),
        Setting("assistant.mask_parties", "bool", "1"),
        Setting("assistant.daily_limit_user", "int", "30", maximum="100000"),
        Setting("assistant.daily_limit_org", "int", "300", maximum="1000000"),
        Setting("assistant.max_rows", "int", "50", minimum="1", maximum="1000"),
    ),
    router="buildowl.modules.assistant.api:router",
)

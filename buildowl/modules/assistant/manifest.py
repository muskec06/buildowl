"""assistant module manifest: everything core needs to know about this module.

The assistant (PROJECT.md section 10) reads only through the read-only tools other modules
declare in their manifests; it owns no business data. It stays off until the org parameter
`assistant.enabled` is "1" (D-132)."""

from buildowl.core.registry import Manifest, Permission

MANIFEST = Manifest(
    name="assistant",
    version="0.1.0",
    label_key="assistant.title",
    permissions=(
        Permission("assistant.use", roles=("viewer", "editor", "approver", "finance", "admin")),
    ),
    router="buildowl.modules.assistant.api:router",
)

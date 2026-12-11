"""procurement module manifest: everything core needs to know about this module.

Request documents publish procurement.request.{submitted,approved,returned,cancelled} (core)."""

from buildowl.core.registry import DocumentType, Manifest, Permission

_READ = ("viewer", "editor", "approver", "finance", "purchasing", "site", "admin")

MANIFEST = Manifest(
    name="procurement",
    version="0.1.0",
    label_key="procurement.title",
    permissions=(
        Permission("procurement.read", roles=_READ),
        # Site staff ask for material; purchasing turns requests into quotes and orders.
        Permission("procurement.request.write", roles=("editor", "purchasing", "site", "admin")),
        Permission("procurement.request.approve", roles=("approver", "admin")),
        Permission("procurement.quote.write", roles=("purchasing", "admin")),
    ),
    # Menu entry comes with the screens (step 04).
    document_types=(
        DocumentType(
            code="procurement.request",
            prefix="TLP",
            label_key="procurement.doc.request",
            table="procurement_request",
            web_path="/procurement/requests/{entity_id}",
        ),
    ),
    router="buildowl.modules.procurement.api:router",
)

"""cost module manifest: everything core needs to know about this module.

Budget documents publish cost.budget.{submitted,approved,returned,cancelled} (core)."""

from buildowl.core.registry import DocumentType, Manifest, Permission

MANIFEST = Manifest(
    name="cost",
    version="0.1.0",
    label_key="cost.title",
    permissions=(
        # Cost figures are money: site staff do not see them (PROJECT.md section 7).
        Permission(
            "cost.read", roles=("viewer", "editor", "approver", "finance", "purchasing", "admin")
        ),
        Permission("cost.budget.write", roles=("editor", "admin")),
        Permission("cost.budget.approve", roles=("approver", "admin")),
    ),
    document_types=(
        DocumentType(
            code="cost.budget",
            prefix="BTC",
            label_key="cost.doc.budget",
            table="cost_budget",
            web_path="/cost/budgets/{entity_id}",
        ),
    ),
    router="buildowl.modules.cost.api:router",
)

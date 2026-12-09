"""contract module manifest: everything core needs to know about this module."""

from buildowl.core.registry import DocumentType, Manifest, MenuItem, Permission, Subscription
from buildowl.modules.contract import events

MANIFEST = Manifest(
    name="contract",
    version="0.1.0",
    label_key="contract.title",
    permissions=(
        Permission("contract.read", roles=("viewer", "editor", "approver", "finance", "admin")),
        Permission("contract.write", roles=("editor", "admin")),
        Permission("contract.approve", roles=("approver", "admin")),
        Permission("contract.claim.write", roles=("editor", "admin")),
        Permission("contract.claim.approve", roles=("approver", "admin")),
    ),
    menu=(MenuItem(key="contract.menu", path="/contract", permission="contract.read", order=10),),
    document_types=(
        DocumentType(
            code="contract.contract",
            prefix="SOZ",
            label_key="contract.doc.contract",
            table="contract_contract",
            write_permission="contract.write",
            approve_permission="contract.approve",
        ),
        DocumentType(
            code="contract.claim",
            prefix="HKD",
            label_key="contract.doc.claim",
            table="contract_claim",
        ),
    ),
    publishes=(events.CONTRACT_CREATED, events.CLAIM_RECORDED),
    subscriptions=(
        # veto: a contract with live claims cannot be cancelled (D-080)
        Subscription(
            "contract.contract.cancelled", "buildowl.modules.contract.service:on_contract_cancelled"
        ),
    ),
    router="buildowl.modules.contract.api:router",
)

"""contract module manifest: everything core needs to know about this module."""

from buildowl.core.registry import DocumentType, Manifest, MenuItem, Permission
from buildowl.modules.contract import events

MANIFEST = Manifest(
    name="contract",
    version="0.1.0",
    label_key="contract.title",
    permissions=(
        Permission("contract.read", roles=("viewer", "editor", "approver", "finance", "admin")),
        Permission("contract.write", roles=("editor", "admin")),
        Permission("contract.claim.write", roles=("editor", "admin")),
        Permission("contract.claim.approve", roles=("approver", "admin")),
    ),
    menu=(MenuItem(key="contract.menu", path="/contract", permission="contract.read", order=10),),
    document_types=(
        DocumentType(code="contract.contract", prefix="SOZ", label_key="contract.doc.contract"),
        DocumentType(code="contract.claim", prefix="HKD", label_key="contract.doc.claim"),
    ),
    publishes=(events.CONTRACT_CREATED, events.CLAIM_RECORDED),
)

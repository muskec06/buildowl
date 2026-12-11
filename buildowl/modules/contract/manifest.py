"""contract module manifest: everything core needs to know about this module."""

from buildowl.core.registry import (
    AssistantTool,
    DashboardWidget,
    DocumentType,
    Manifest,
    MenuItem,
    Permission,
    Provider,
    Subscription,
)
from buildowl.modules.contract import events

_SUMMARY = "buildowl.modules.contract.summary"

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
    menu=(
        MenuItem(key="contract.menu", path="/contract", permission="contract.read", order=10),
        MenuItem(
            key="contract.menu.claims",
            path="/contract/claims",
            permission="contract.read",
            order=11,
        ),
    ),
    document_types=(
        DocumentType(
            code="contract.contract",
            prefix="SOZ",
            label_key="contract.doc.contract",
            table="contract_contract",
            write_permission="contract.write",
            approve_permission="contract.approve",
            web_path="/contract/{entity_id}",
        ),
        DocumentType(
            code="contract.claim",
            prefix="HKD",
            label_key="contract.doc.claim",
            table="contract_claim",
            web_path="/contract/claims/{entity_id}",
        ),
    ),
    widgets=(
        DashboardWidget("contract.totals", "contract.read", order=10, size="full"),
        DashboardWidget("contract.monthly", "contract.read", order=20),
        DashboardWidget("contract.by_unit", "contract.read", order=30),
        DashboardWidget(
            "contract.warnings",
            "contract.read",
            order=40,
            size="full",
            roles=("editor", "approver", "finance", "admin"),
        ),
    ),
    publishes=(events.CONTRACT_CREATED, events.CLAIM_RECORDED),
    subscriptions=(
        # veto: a contract with live claims cannot be cancelled (D-080)
        Subscription(
            "contract.contract.cancelled", "buildowl.modules.contract.service:on_contract_cancelled"
        ),
    ),
    assistant_tools=tuple(
        AssistantTool(
            name=f"contract.{name}",
            description_key=f"contract.tool.{name}",
            permission="contract.read",
            handler=f"{_SUMMARY}:{name}",
            input_model=f"{_SUMMARY}:{query}",
            output_model=f"{_SUMMARY}:{output}",
        )
        for name, query, output in (
            ("project_summary", "SummaryQuery", "ProjectSummaryOut"),
            ("monthly_flow", "MonthlyQuery", "MonthlyFlowOut"),
            ("warnings", "WarningsQuery", "WarningsOut"),
        )
    ),
    provides=(
        Provider("finance.payment_targets", "buildowl.modules.contract.service:payment_targets"),
        Provider("finance.claim_payables", "buildowl.modules.contract.service:claim_payables"),
        Provider("finance.open_targets", "buildowl.modules.contract.service:open_targets"),
        Provider("cost.sources", "buildowl.modules.contract.service:cost_sources"),
    ),
    router="buildowl.modules.contract.api:router",
)

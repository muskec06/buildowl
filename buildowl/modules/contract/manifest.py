"""contract module manifest: everything core needs to know about this module."""

from buildowl.calc import ClaimRates
from buildowl.core.registry import (
    AssistantTool,
    DashboardWidget,
    DocumentType,
    Manifest,
    MenuItem,
    Permission,
    Provider,
    Setting,
    Subscription,
)
from buildowl.modules.contract import events

_SUMMARY = "buildowl.modules.contract.summary"
_CLOSEOUT = "buildowl.modules.contract.closeout"
_EXPLAIN = "buildowl.modules.contract.explain"

_RATES = ClaimRates()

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
        MenuItem(
            key="contract.menu",
            path="/contract",
            permission="contract.read",
            order=10,
            icon="file-signature",
            group="menu.group.contract",
        ),
        MenuItem(
            key="contract.menu.claims",
            path="/contract/claims",
            permission="contract.read",
            order=11,
            icon="receipt",
            group="menu.group.contract",
        ),
    ),
    document_types=(
        DocumentType(
            code="contract.contract",
            describe="buildowl.modules.contract.describe:contract",
            prefix="SOZ",
            label_key="contract.doc.contract",
            table="contract_contract",
            write_permission="contract.write",
            approve_permission="contract.approve",
            web_path="/contract/{entity_id}",
        ),
        DocumentType(
            code="contract.claim",
            describe="buildowl.modules.contract.describe:claim",
            prefix="HKD",
            label_key="contract.doc.claim",
            table="contract_claim",
            web_path="/contract/claims/{entity_id}",
        ),
        # closeout (D-127): one page per record, linked to its contract
        DocumentType(
            code="contract.extra_work",
            describe="buildowl.modules.contract.describe:extra_work",
            prefix="EKI",
            label_key="contract.doc.extra_work",
            table="contract_extra_work",
            web_path="/contract/closeout/{entity_id}",
            write_permission="contract.write",
            approve_permission="contract.approve",
        ),
        DocumentType(
            code="contract.retention_release",
            describe="buildowl.modules.contract.describe:retention_release",
            prefix="TIA",
            label_key="contract.doc.retention_release",
            table="contract_retention_release",
            web_path="/contract/closeout/{entity_id}",
            write_permission="contract.claim.write",
            approve_permission="contract.claim.approve",
        ),
        DocumentType(
            code="contract.final_account",
            describe="buildowl.modules.contract.describe:final_account",
            prefix="KHS",
            label_key="contract.doc.final_account",
            table="contract_final_account",
            web_path="/contract/closeout/{entity_id}",
            write_permission="contract.write",
            approve_permission="contract.approve",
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
        # veto: closeout records keep their contract; a live final account freezes claims
        # and extra work (D-127)
        Subscription("contract.contract.cancelled", f"{_CLOSEOUT}:on_contract_cancelled"),
        Subscription("contract.claim.cancelled", f"{_CLOSEOUT}:on_claim_cancelled"),
        Subscription("contract.extra_work.cancelled", f"{_CLOSEOUT}:on_extra_work_cancelled"),
    ),
    assistant_tools=(
        AssistantTool(
            name="contract.claims",
            description_key="contract.tool.claims",
            permission="contract.read",
            handler=f"{_EXPLAIN}:claims",
            input_model=f"{_EXPLAIN}:ClaimListQuery",
            output_model=f"{_EXPLAIN}:ClaimListOut",
            web_path="/contract/claims",
        ),
        AssistantTool(
            name="contract.claim_explain",
            description_key="contract.tool.claim_explain",
            permission="contract.read",
            handler=f"{_EXPLAIN}:claim_explain",
            input_model=f"{_EXPLAIN}:ClaimExplainQuery",
            output_model=f"{_EXPLAIN}:ClaimExplanationOut",
            web_path="/contract/claims",
        ),
        *(
            AssistantTool(
                name=f"contract.{name}",
                description_key=f"contract.tool.{name}",
                permission="contract.read",
                handler=f"{_SUMMARY}:{name}",
                input_model=f"{_SUMMARY}:{query}",
                output_model=f"{_SUMMARY}:{output}",
                web_path="/contract",
            )
            for name, query, output in (
                ("project_summary", "SummaryQuery", "ProjectSummaryOut"),
                ("monthly_flow", "MonthlyQuery", "MonthlyFlowOut"),
                ("warnings", "WarningsQuery", "WarningsOut"),
            )
        ),
    ),
    provides=(
        Provider("finance.payment_targets", "buildowl.modules.contract.service:payment_targets"),
        Provider("finance.claim_payables", "buildowl.modules.contract.service:claim_payables"),
        Provider("finance.open_targets", "buildowl.modules.contract.service:open_targets"),
        Provider("finance.project_targets", "buildowl.modules.contract.service:project_targets"),
        Provider("cost.sources", "buildowl.modules.contract.service:cost_sources"),
        Provider("core.due", "buildowl.modules.contract.reminders:due"),
        Provider("core.search", "buildowl.modules.contract.overview:search"),
        Provider("core.project_overview", "buildowl.modules.contract.overview:overview"),
    ),
    settings=(
        Setting("contract.reminder_days", "int", "30", maximum="365"),
        *(
            Setting(f"rate.{name}", "rate", str(getattr(_RATES, name)), project=True)
            for name in ("retention", "overhead", "stamp", "vat", "withholding")
        ),
    ),
    router="buildowl.modules.contract.api:router",
)

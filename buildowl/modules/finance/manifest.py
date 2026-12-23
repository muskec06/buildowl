"""finance module manifest: everything core needs to know about this module."""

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

_SERVICE = "buildowl.modules.finance.service"

MANIFEST = Manifest(
    name="finance",
    version="0.1.0",
    label_key="finance.title",
    permissions=(
        Permission("finance.read", roles=("viewer", "editor", "approver", "finance", "admin")),
        Permission("finance.payment.write", roles=("finance", "admin")),
        Permission("finance.payment.approve", roles=("approver", "admin")),
        Permission("finance.cheque.write", roles=("finance", "admin")),
    ),
    menu=(
        MenuItem(
            key="finance.menu",
            path="/finance",
            permission="finance.read",
            order=20,
            icon="wallet",
            group="menu.group.finance",
        ),
        MenuItem(
            key="finance.menu.cheques",
            path="/finance/cheques",
            permission="finance.read",
            order=21,
            icon="banknote",
            group="menu.group.finance",
        ),
    ),
    document_types=(
        DocumentType(
            code="finance.payment",
            describe="buildowl.modules.finance.describe:payment",
            prefix="ODM",
            label_key="finance.doc.payment",
            table="finance_payment",
            web_path="/finance/payments/{entity_id}",
        ),
    ),
    widgets=(
        DashboardWidget("finance.cashflow", "finance.read", order=50, roles=("finance", "admin")),
    ),
    subscriptions=(
        # veto: a claim / contract / purchase order / expense that live payments settle
        # cannot be cancelled
        Subscription("contract.claim.cancelled", f"{_SERVICE}:on_claim_cancelled"),
        Subscription("contract.contract.cancelled", f"{_SERVICE}:on_contract_cancelled"),
        Subscription("contract.retention_release.cancelled", f"{_SERVICE}:on_release_cancelled"),
        Subscription("procurement.order.cancelled", f"{_SERVICE}:on_order_cancelled"),
        Subscription("cost.expense.cancelled", f"{_SERVICE}:on_expense_cancelled"),
    ),
    provides=(
        Provider("contract.payments", f"{_SERVICE}:contract_payments"),
        Provider("cost.paid", f"{_SERVICE}:cost_paid"),
        Provider("core.search", "buildowl.modules.finance.cheques:search"),
        Provider("core.due", "buildowl.modules.finance.cheques:due"),
    ),
    settings=(Setting("finance.reminder_days", "int", "7", maximum="365"),),
    assistant_tools=(
        AssistantTool(
            name="finance.cash_flow",
            description_key="finance.tool.cash_flow",
            permission="finance.read",
            handler="buildowl.modules.finance.api:cash_flow_tool",
            input_model="buildowl.modules.finance.schemas:CashFlowQuery",
            output_model="buildowl.modules.finance.schemas:CashFlowOut",
            web_path="/",
        ),
    ),
    router="buildowl.modules.finance.api:router",
)

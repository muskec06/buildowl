"""cost module manifest: everything core needs to know about this module.

Budget and expense documents publish cost.{budget,expense}.{submitted,approved,returned,
cancelled} (core). Finance vetoes cancelling an expense that live payments settle."""

from buildowl.core.registry import (
    AssistantTool,
    DashboardWidget,
    DocumentType,
    Manifest,
    MenuItem,
    Permission,
    Provider,
)

_SERVICE = "buildowl.modules.cost.service"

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
        Permission("cost.expense.write", roles=("editor", "finance", "purchasing", "admin")),
        Permission("cost.expense.approve", roles=("approver", "admin")),
    ),
    menu=(
        MenuItem(
            key="cost.menu",
            path="/cost",
            permission="cost.read",
            order=27,
            icon="calculator",
            group="menu.group.finance",
        ),
        MenuItem(
            key="cost.menu.expenses",
            path="/cost/expenses",
            permission="cost.read",
            order=28,
            icon="coins",
            group="menu.group.finance",
        ),
    ),
    widgets=(
        DashboardWidget(
            "cost.summary", "cost.read", order=55, roles=("editor", "approver", "admin")
        ),
    ),
    document_types=(
        DocumentType(
            code="cost.budget",
            describe="buildowl.modules.cost.describe:budget",
            prefix="BTC",
            label_key="cost.doc.budget",
            table="cost_budget",
            web_path="/cost/budgets/{entity_id}",
        ),
        DocumentType(
            code="cost.expense",
            describe="buildowl.modules.cost.describe:expense",
            prefix="GDR",
            label_key="cost.doc.expense",
            table="cost_expense",
            web_path="/cost/expenses/{entity_id}",
        ),
    ),
    provides=(
        Provider("finance.payment_targets", f"{_SERVICE}:payment_targets"),
        Provider("finance.open_targets", f"{_SERVICE}:open_targets"),
        Provider("core.project_overview", f"{_SERVICE}:overview"),
    ),
    assistant_tools=(
        AssistantTool(
            name="cost.project_cost",
            description_key="cost.tool.project_cost",
            permission="cost.read",
            handler="buildowl.modules.cost.api:project_cost_tool",
            input_model="buildowl.modules.cost.schemas:ProjectCostQuery",
            output_model="buildowl.modules.cost.schemas:ProjectCostOut",
            web_path="/cost",
        ),
    ),
    router="buildowl.modules.cost.api:router",
)

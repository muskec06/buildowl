"""procurement module manifest: everything core needs to know about this module.

Request and order documents publish procurement.{request,order}.{submitted,approved,returned,
cancelled} (core); deliveries publish procurement.delivery.recorded."""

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
from buildowl.modules.procurement import events

_SERVICE = "buildowl.modules.procurement.service"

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
        Permission("procurement.order.write", roles=("purchasing", "admin")),
        Permission("procurement.order.approve", roles=("approver", "admin")),
        Permission("procurement.delivery.write", roles=("purchasing", "site", "admin")),
    ),
    menu=(
        MenuItem(
            key="procurement.menu",
            path="/procurement",
            permission="procurement.read",
            order=25,
            icon="shopping-cart",
            group="menu.group.purchasing",
        ),
        MenuItem(
            key="procurement.menu.orders",
            path="/procurement/orders",
            permission="procurement.read",
            order=26,
            icon="package",
            group="menu.group.purchasing",
        ),
    ),
    widgets=(
        DashboardWidget(
            "procurement.open_orders",
            "procurement.read",
            order=60,
            roles=("purchasing", "site", "admin"),
        ),
    ),
    document_types=(
        DocumentType(
            code="procurement.request",
            describe="buildowl.modules.procurement.describe:request",
            prefix="TLP",
            label_key="procurement.doc.request",
            table="procurement_request",
            web_path="/procurement/requests/{entity_id}",
            has_amount=False,
        ),
        DocumentType(
            code="procurement.order",
            describe="buildowl.modules.procurement.describe:order",
            prefix="SPR",
            label_key="procurement.doc.order",
            table="procurement_order",
            web_path="/procurement/orders/{entity_id}",
        ),
    ),
    publishes=(events.DELIVERY_RECORDED,),
    subscriptions=(
        # veto: an order with deliveries cannot be cancelled
        Subscription("procurement.order.cancelled", f"{_SERVICE}:on_order_cancelled"),
    ),
    provides=(
        Provider("finance.payment_targets", f"{_SERVICE}:payment_targets"),
        Provider("finance.open_targets", f"{_SERVICE}:open_targets"),
        Provider("supplier.order_deliveries", f"{_SERVICE}:order_deliveries"),
        Provider("cost.sources", f"{_SERVICE}:cost_sources"),
        Provider("core.due", f"{_SERVICE}:due"),
    ),
    settings=(Setting("procurement.reminder_days", "int", "3", maximum="365"),),
    assistant_tools=(
        AssistantTool(
            name="procurement.open_orders",
            description_key="procurement.tool.open_orders",
            permission="procurement.read",
            handler="buildowl.modules.procurement.api:open_orders_tool",
            input_model="buildowl.modules.procurement.schemas:OpenOrdersQuery",
            output_model="buildowl.modules.procurement.schemas:OpenOrdersOut",
            web_path="/procurement/orders",
        ),
    ),
    router="buildowl.modules.procurement.api:router",
)

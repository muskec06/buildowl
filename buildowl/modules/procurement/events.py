"""Event names published by procurement (list them in MANIFEST.publishes).

Order documents publish procurement.order.{submitted,approved,returned,cancelled} (core)."""

DELIVERY_RECORDED = "procurement.delivery.recorded"  # {order_id, delivery_id, delivered_on}

"""
Order database model ("orders" collection).

Order items are EMBEDDED inside the order. We copy the product name and
price at the moment of purchase, so later price changes do not alter
old orders.

{
    "_id", "user_id", "status",
    "order_items": [{ "product_id", "name", "price", "quantity", "subtotal" }],
    "shipping_address": { ... },
    "subtotal", "tax", "total_amount",
    "created_at", "updated_at"
}
"""

from enum import Enum

ORDERS_COLLECTION = "orders"


class OrderStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


# Which status changes are allowed (admin workflow)
ALLOWED_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.PENDING: {OrderStatus.CONFIRMED, OrderStatus.CANCELLED},
    OrderStatus.CONFIRMED: {OrderStatus.SHIPPED, OrderStatus.CANCELLED},
    OrderStatus.SHIPPED: {OrderStatus.DELIVERED},
    OrderStatus.DELIVERED: set(),
    OrderStatus.CANCELLED: set(),
}

# A customer may cancel only before the order is shipped
CUSTOMER_CANCELLABLE = {OrderStatus.PENDING, OrderStatus.CONFIRMED}
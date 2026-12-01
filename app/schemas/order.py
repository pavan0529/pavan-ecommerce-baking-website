from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field

from app.schemas.common import PaginatedResponse


class OrderStatus(str, Enum):
    """The five stages an order can be in."""
    PENDING = "pending"
    CONFIRMED = "confirmed"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class ShippingAddress(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    phone: str = Field(..., pattern=r"^[0-9+\- ]{7,15}$")
    address_line1: str = Field(..., min_length=3, max_length=200)
    address_line2: str | None = Field(default=None, max_length=200)
    city: str = Field(..., min_length=2, max_length=50)
    state: str = Field(..., min_length=2, max_length=50)
    postal_code: str = Field(..., pattern=r"^[0-9A-Za-z -]{4,10}$")
    country: str = Field(default="India", max_length=50)


class OrderCreate(BaseModel):
    shipping_address: ShippingAddress


class OrderItem(BaseModel):
    product_id: str
    name: str
    price: float
    quantity: int
    subtotal: float


class OrderResponse(BaseModel):
    id: str
    user_id: str
    status: OrderStatus
    order_items: list[OrderItem]
    shipping_address: ShippingAddress
    subtotal: float
    tax: float
    total_amount: float
    created_at: datetime
    updated_at: datetime


class OrderListResponse(PaginatedResponse):
    items: list[OrderResponse]


class OrderStatusUpdate(BaseModel):
    status: OrderStatus


class OrderAnalytics(BaseModel):
    total_orders: int
    total_sales: float
    average_order_value: float
    orders_by_status: dict[str, int]
    total_customers: int
    total_products: int

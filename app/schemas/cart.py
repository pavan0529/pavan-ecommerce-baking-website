from datetime import datetime

from pydantic import BaseModel, Field


class CartItemAdd(BaseModel):
    product_id: str
    quantity: int = Field(default=1, ge=1, le=50)


class CartItemUpdate(BaseModel):
    item_id: str
    quantity: int = Field(..., ge=1, le=50)


class CartItemResponse(BaseModel):
    id: str
    product_id: str
    name: str
    price: float
    quantity: int
    subtotal: float
    stock_available: int
    in_stock: bool
    image: str | None = None
    added_at: datetime


class CartResponse(BaseModel):
    items: list[CartItemResponse]
    total_items: int
    subtotal: float
    tax: float
    total: float

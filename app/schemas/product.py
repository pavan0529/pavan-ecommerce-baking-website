from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import PaginatedResponse


class ProductCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    description: str = Field(..., min_length=5, max_length=2000)
    price: float = Field(..., gt=0, description="Price in rupees")
    sku: str = Field(..., min_length=3, max_length=30, pattern=r"^[A-Za-z0-9-]+$")
    category_id: str
    stock_quantity: int = Field(..., ge=0)
    is_active: bool = True

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "Belgian Chocolate Truffle Cake",
                "description": "Rich dark chocolate truffle cake, 500g",
                "price": 650,
                "sku": "CAKE-TRUF-500",
                "category_id": "<category id>",
                "stock_quantity": 20,
                "is_active": True,
            }
        }
    )


class ProductUpdate(BaseModel):
    """All fields optional: only the fields you send are changed."""

    name: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, min_length=5, max_length=2000)
    price: float | None = Field(default=None, gt=0)
    sku: str | None = Field(default=None, min_length=3, max_length=30, pattern=r"^[A-Za-z0-9-]+$")
    category_id: str | None = None
    stock_quantity: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


class ProductResponse(BaseModel):
    id: str
    name: str
    description: str
    price: float
    sku: str
    category_id: str
    stock_quantity: int
    images: list[str]
    is_active: bool
    average_rating: float
    review_count: int
    created_by: str
    created_at: datetime
    updated_at: datetime


class ProductListResponse(PaginatedResponse):
    items: list[ProductResponse]

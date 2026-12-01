"""Public product browsing. No login required."""

from fastapi import APIRouter, Depends, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.database.connection import get_database
from app.schemas.product import ProductListResponse, ProductResponse
from app.models import product as product_service

router = APIRouter(prefix="/products", tags=["Products"])


@router.get("", response_model=ProductListResponse)
async def browse_products(
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=100),
    search: str | None = Query(None, max_length=100, description="Search in name and description"),
    category_id: str | None = Query(None),
    min_price: float | None = Query(None, ge=0),
    max_price: float | None = Query(None, ge=0),
    sort_by: str = Query("newest", pattern="^(newest|price_asc|price_desc|rating|name)$"),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """List active products with search, filters, sorting and pagination."""
    return await product_service.list_products(
        db, page=page, page_size=page_size, search=search, category_id=category_id,
        min_price=min_price, max_price=max_price, sort_by=sort_by, only_active=True,
    )


@router.get("/{product_id}", response_model=ProductResponse)
async def product_details(product_id: str, db: AsyncIOMotorDatabase = Depends(get_database)):
    return await product_service.get_product_or_404(db, product_id, only_active=True)

"""Customer order endpoints."""

from fastapi import APIRouter, Depends, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.security import get_current_user
from app.database.connection import get_database
from app.schemas.order import OrderCreate, OrderListResponse, OrderResponse
from app.models import order as order_service

router = APIRouter(prefix="/orders", tags=["Orders"])


@router.post("", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def place_order(
    data: OrderCreate,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Turns your cart into an order: checks stock, reduces inventory, clears the cart."""
    return await order_service.place_order(db, user["id"], data.shipping_address)


@router.get("", response_model=OrderListResponse)
async def my_orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    return await order_service.list_user_orders(db, user["id"], page, page_size)


@router.get("/{order_id}", response_model=OrderResponse)
async def order_details(
    order_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    return await order_service.get_order_or_404(db, order_id, user_id=user["id"])


@router.post("/{order_id}/cancel", response_model=OrderResponse)
async def cancel_order(
    order_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Allowed only while the order is pending or confirmed. Stock is restored."""
    return await order_service.cancel_order(db, order_id, user["id"])

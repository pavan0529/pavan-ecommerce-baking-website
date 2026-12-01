"""Admin order management and analytics."""

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.security import get_current_admin
from app.database.connection import get_database
from app.models.order import OrderStatus
from app.schemas.order import OrderAnalytics, OrderListResponse, OrderResponse, OrderStatusUpdate
from app.models import order as order_service

router = APIRouter(
    prefix="/admin/orders",
    tags=["Admin - Orders"],
    dependencies=[Depends(get_current_admin)],
)


@router.get("", response_model=OrderListResponse)
async def list_all_orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: OrderStatus | None = None,
    user_id: str | None = Query(None, description="Filter by customer id"),
    start_date: datetime | None = Query(None, description="e.g. 2026-11-01T00:00:00Z"),
    end_date: datetime | None = Query(None, description="e.g. 2026-11-30T23:59:59Z"),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    return await order_service.admin_list_orders(
        db, page, page_size, status, user_id, start_date, end_date
    )


@router.get("/analytics", response_model=OrderAnalytics)
async def analytics(db: AsyncIOMotorDatabase = Depends(get_database)):
    """Total sales (excluding cancelled orders), order counts by status, and more."""
    return await order_service.get_analytics(db)


@router.get("/{order_id}", response_model=OrderResponse)
async def get_any_order(order_id: str, db: AsyncIOMotorDatabase = Depends(get_database)):
    return await order_service.get_order_or_404(db, order_id)


@router.patch("/{order_id}/status", response_model=OrderResponse)
async def update_order_status(
    order_id: str, data: OrderStatusUpdate, db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Flow: pending → confirmed → shipped → delivered (cancel allowed before shipping)."""
    return await order_service.admin_update_status(db, order_id, data.status)

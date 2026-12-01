"""Shopping cart endpoints. Each user only ever sees their own cart."""

from fastapi import APIRouter, Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.security import get_current_user
from app.database.connection import get_database
from app.schemas.cart import CartItemAdd, CartItemUpdate, CartResponse
from app.models import cart as cart_service

router = APIRouter(prefix="/cart", tags=["Cart"])


@router.get("", response_model=CartResponse)
async def view_cart(
    user: dict = Depends(get_current_user), db: AsyncIOMotorDatabase = Depends(get_database)
):
    return await cart_service.get_cart(db, user["id"])


@router.post("/add", response_model=CartResponse)
async def add_item(
    data: CartItemAdd,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Adds the product, or increases its quantity if it is already in the cart."""
    await cart_service.add_to_cart(db, user["id"], data.product_id, data.quantity)
    return await cart_service.get_cart(db, user["id"])


@router.put("/update", response_model=CartResponse)
async def update_item(
    data: CartItemUpdate,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Set the exact quantity of a cart item."""
    await cart_service.update_quantity(db, user["id"], data.item_id, data.quantity)
    return await cart_service.get_cart(db, user["id"])


@router.delete("/remove/{item_id}", response_model=CartResponse)
async def remove_item(
    item_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    await cart_service.remove_item(db, user["id"], item_id)
    return await cart_service.get_cart(db, user["id"])


@router.delete("/clear", response_model=CartResponse)
async def clear_cart(
    user: dict = Depends(get_current_user), db: AsyncIOMotorDatabase = Depends(get_database)
):
    await cart_service.clear_cart(db, user["id"])
    return await cart_service.get_cart(db, user["id"])

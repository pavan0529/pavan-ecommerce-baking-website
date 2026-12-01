"""
Cart model ("cart_items" collection) and its database operations.

One document per product in a user's cart:
{ "_id", "user_id", "product_id", "quantity", "added_at", "updated_at" }

Every query filters by user_id, so users can never touch each other's carts.
"""

from bson import ObjectId
from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError

from app.core.config import settings
from app.core.utils import to_object_id, utc_now
from app.database.connection import CART_ITEMS, PRODUCTS
from app.models.product import get_product_or_404


def new_cart_item_document(user_id: str, product_id: str, quantity: int) -> dict:
    now = utc_now()
    return {
        "user_id": user_id,
        "product_id": product_id,
        "quantity": quantity,
        "added_at": now,
        "updated_at": now,
    }


def _check_stock(product: dict, quantity: int) -> None:
    if product["stock_quantity"] < quantity:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Only {product['stock_quantity']} unit(s) of '{product['name']}' in stock",
        )


async def _get_own_item_or_404(db: AsyncIOMotorDatabase, user_id: str, item_id: str) -> dict:
    # Filtering by user_id means a user can never touch another user's cart
    item = await db[CART_ITEMS].find_one(
        {"_id": to_object_id(item_id, "cart item id"), "user_id": user_id}
    )
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cart item not found")
    return item


async def add_to_cart(db: AsyncIOMotorDatabase, user_id: str, product_id: str, quantity: int) -> None:
    product = await get_product_or_404(db, product_id, only_active=True)
    cart = db[CART_ITEMS]

    existing = await cart.find_one({"user_id": user_id, "product_id": product_id})
    if existing:
        new_quantity = existing["quantity"] + quantity
        _check_stock(product, new_quantity)
        await cart.update_one(
            {"_id": existing["_id"]},
            {"$set": {"quantity": new_quantity, "updated_at": utc_now()}},
        )
    else:
        _check_stock(product, quantity)
        try:
            await cart.insert_one(new_cart_item_document(user_id, product_id, quantity))
        except DuplicateKeyError:
            raise HTTPException(status.HTTP_409_CONFLICT, "Item was just added, please retry")


async def update_quantity(db: AsyncIOMotorDatabase, user_id: str, item_id: str, quantity: int) -> None:
    item = await _get_own_item_or_404(db, user_id, item_id)
    product = await get_product_or_404(db, item["product_id"], only_active=True)
    _check_stock(product, quantity)
    await db[CART_ITEMS].update_one(
        {"_id": item["_id"]}, {"$set": {"quantity": quantity, "updated_at": utc_now()}}
    )


async def remove_item(db: AsyncIOMotorDatabase, user_id: str, item_id: str) -> None:
    item = await _get_own_item_or_404(db, user_id, item_id)
    await db[CART_ITEMS].delete_one({"_id": item["_id"]})


async def clear_cart(db: AsyncIOMotorDatabase, user_id: str) -> None:
    await db[CART_ITEMS].delete_many({"user_id": user_id})


async def get_cart(db: AsyncIOMotorDatabase, user_id: str) -> dict:
    """Build the cart with live product prices, stock status and totals."""
    items = []
    subtotal = 0.0
    total_items = 0

    async for cart_item in db[CART_ITEMS].find({"user_id": user_id}).sort("added_at", 1):
        product = await db[PRODUCTS].find_one({"_id": ObjectId(cart_item["product_id"])})
        if product is None:
            # Product was deleted: silently drop it from the cart
            await db[CART_ITEMS].delete_one({"_id": cart_item["_id"]})
            continue

        line_total = round(product["price"] * cart_item["quantity"], 2)
        in_stock = product["is_active"] and product["stock_quantity"] >= cart_item["quantity"]
        items.append(
            {
                "id": str(cart_item["_id"]),
                "product_id": cart_item["product_id"],
                "name": product["name"],
                "price": product["price"],
                "quantity": cart_item["quantity"],
                "subtotal": line_total,
                "stock_available": product["stock_quantity"],
                "in_stock": in_stock,
                "image": product["images"][0] if product.get("images") else None,
                "added_at": cart_item["added_at"],
            }
        )
        subtotal += line_total
        total_items += cart_item["quantity"]

    subtotal = round(subtotal, 2)
    tax = round(subtotal * settings.TAX_RATE, 2)
    return {
        "items": items,
        "total_items": total_items,
        "subtotal": subtotal,
        "tax": tax,
        "total": round(subtotal + tax, 2),
    }

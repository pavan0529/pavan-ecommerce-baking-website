"""
Business logic for orders.

Stock safety: each product's stock is reduced with ONE atomic MongoDB
update that only succeeds if enough stock is left
({"stock_quantity": {"$gte": qty}}). If any product fails, the stock
already taken for earlier products is put back, so stock never goes
negative and never gets "lost".
"""

import math
from datetime import datetime

from bson import ObjectId
from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.config import settings
from app.models.cart import CART_COLLECTION
from app.models.order import (
    ALLOWED_TRANSITIONS,
    CUSTOMER_CANCELLABLE,
    ORDERS_COLLECTION,
    OrderStatus,
)
from app.models.product import PRODUCTS_COLLECTION
from app.models.user import USERS_COLLECTION
from app.schemas.order import ShippingAddress
from app.utils.object_id import serialize_doc, to_object_id, utc_now


async def _restore_stock(db: AsyncIOMotorDatabase, items: list[dict]) -> None:
    for item in items:
        await db[PRODUCTS_COLLECTION].update_one(
            {"_id": ObjectId(item["product_id"])},
            {"$inc": {"stock_quantity": item["quantity"]}},
        )


async def place_order(db: AsyncIOMotorDatabase, user_id: str, address: ShippingAddress) -> dict:
    cart_items = await db[CART_COLLECTION].find({"user_id": user_id}).to_list(length=None)
    if not cart_items:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Your cart is empty")

    reserved: list[dict] = []  # items whose stock we already reduced
    order_items: list[dict] = []
    try:
        for cart_item in cart_items:
            qty = cart_item["quantity"]
            product = await db[PRODUCTS_COLLECTION].find_one_and_update(
                {
                    "_id": ObjectId(cart_item["product_id"]),
                    "is_active": True,
                    "stock_quantity": {"$gte": qty},
                },
                {"$inc": {"stock_quantity": -qty}, "$set": {"updated_at": utc_now()}},
            )
            if product is None:
                existing = await db[PRODUCTS_COLLECTION].find_one(
                    {"_id": ObjectId(cart_item["product_id"])}
                )
                name = existing["name"] if existing else "A product"
                raise HTTPException(
                    status.HTTP_400_BAD_REQUEST,
                    f"'{name}' is unavailable or does not have {qty} unit(s) in stock",
                )
            reserved.append({"product_id": cart_item["product_id"], "quantity": qty})
            order_items.append(
                {
                    "product_id": cart_item["product_id"],
                    "name": product["name"],
                    "price": product["price"],
                    "quantity": qty,
                    "subtotal": round(product["price"] * qty, 2),
                }
            )
    except HTTPException:
        await _restore_stock(db, reserved)
        raise

    subtotal = round(sum(i["subtotal"] for i in order_items), 2)
    tax = round(subtotal * settings.TAX_RATE, 2)
    now = utc_now()
    order = {
        "user_id": user_id,
        "status": OrderStatus.PENDING.value,
        "order_items": order_items,
        "shipping_address": address.model_dump(),
        "subtotal": subtotal,
        "tax": tax,
        "total_amount": round(subtotal + tax, 2),
        "created_at": now,
        "updated_at": now,
    }
    try:
        result = await db[ORDERS_COLLECTION].insert_one(order)
    except Exception:
        await _restore_stock(db, reserved)
        raise

    await db[CART_COLLECTION].delete_many({"user_id": user_id})
    order["_id"] = result.inserted_id
    return serialize_doc(order)


async def get_order_or_404(db: AsyncIOMotorDatabase, order_id: str, user_id: str | None = None) -> dict:
    """If user_id is given, the order must belong to that user (else 404)."""
    query: dict = {"_id": to_object_id(order_id, "order id")}
    if user_id is not None:
        query["user_id"] = user_id
    order = await db[ORDERS_COLLECTION].find_one(query)
    if order is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Order not found")
    return serialize_doc(order)


async def _paginate(db: AsyncIOMotorDatabase, query: dict, page: int, page_size: int) -> dict:
    total = await db[ORDERS_COLLECTION].count_documents(query)
    cursor = (
        db[ORDERS_COLLECTION]
        .find(query)
        .sort("created_at", -1)
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    return {
        "items": [serialize_doc(o) async for o in cursor],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": math.ceil(total / page_size) if total else 0,
    }


async def list_user_orders(db: AsyncIOMotorDatabase, user_id: str, page: int, page_size: int) -> dict:
    return await _paginate(db, {"user_id": user_id}, page, page_size)


async def cancel_order(db: AsyncIOMotorDatabase, order_id: str, user_id: str) -> dict:
    order = await get_order_or_404(db, order_id, user_id)
    if OrderStatus(order["status"]) not in CUSTOMER_CANCELLABLE:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Order cannot be cancelled when it is '{order['status']}'",
        )
    return await _set_status(db, order, OrderStatus.CANCELLED)


async def _set_status(db: AsyncIOMotorDatabase, order: dict, new_status: OrderStatus) -> dict:
    # Only update if the status is still what we read (prevents double-cancelling)
    result = await db[ORDERS_COLLECTION].update_one(
        {"_id": ObjectId(order["id"]), "status": order["status"]},
        {"$set": {"status": new_status.value, "updated_at": utc_now()}},
    )
    if result.modified_count == 0:
        raise HTTPException(status.HTTP_409_CONFLICT, "Order was changed by someone else, retry")
    if new_status == OrderStatus.CANCELLED:
        await _restore_stock(db, order["order_items"])
    return await get_order_or_404(db, order["id"])


# ---------------- Admin ----------------
async def admin_list_orders(
    db: AsyncIOMotorDatabase,
    page: int,
    page_size: int,
    status_filter: OrderStatus | None,
    user_id: str | None,
    start_date: datetime | None,
    end_date: datetime | None,
) -> dict:
    query: dict = {}
    if status_filter:
        query["status"] = status_filter.value
    if user_id:
        to_object_id(user_id, "user id")
        query["user_id"] = user_id
    if start_date or end_date:
        query["created_at"] = {}
        if start_date:
            query["created_at"]["$gte"] = start_date
        if end_date:
            query["created_at"]["$lte"] = end_date
    return await _paginate(db, query, page, page_size)


async def admin_update_status(db: AsyncIOMotorDatabase, order_id: str, new_status: OrderStatus) -> dict:
    order = await get_order_or_404(db, order_id)
    current = OrderStatus(order["status"])
    if new_status not in ALLOWED_TRANSITIONS[current]:
        allowed = ", ".join(s.value for s in ALLOWED_TRANSITIONS[current]) or "none"
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Cannot change status from '{current.value}' to '{new_status.value}'. Allowed: {allowed}",
        )
    return await _set_status(db, order, new_status)


async def get_analytics(db: AsyncIOMotorDatabase) -> dict:
    by_status = {s.value: 0 for s in OrderStatus}
    async for row in db[ORDERS_COLLECTION].aggregate(
        [{"$group": {"_id": "$status", "count": {"$sum": 1}}}]
    ):
        by_status[row["_id"]] = row["count"]

    total_sales = 0.0
    sales_orders = 0
    async for row in db[ORDERS_COLLECTION].aggregate(
        [
            {"$match": {"status": {"$ne": OrderStatus.CANCELLED.value}}},
            {"$group": {"_id": None, "sales": {"$sum": "$total_amount"}, "count": {"$sum": 1}}},
        ]
    ):
        total_sales, sales_orders = row["sales"], row["count"]

    return {
        "total_orders": sum(by_status.values()),
        "total_sales": round(total_sales, 2),
        "average_order_value": round(total_sales / sales_orders, 2) if sales_orders else 0.0,
        "orders_by_status": by_status,
        "total_customers": await db[USERS_COLLECTION].count_documents({"is_admin": False}),
        "total_products": await db[PRODUCTS_COLLECTION].count_documents({}),
    }
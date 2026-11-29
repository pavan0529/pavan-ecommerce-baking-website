"""Business logic for product reviews and ratings."""

import math

from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError

from app.models.order import ORDERS_COLLECTION, OrderStatus
from app.models.product import PRODUCTS_COLLECTION
from app.models.review import REVIEWS_COLLECTION, new_review_document
from app.schemas.review import ReviewCreate, ReviewUpdate
from app.services.product_service import get_product_or_404
from app.utils.object_id import serialize_doc, to_object_id, utc_now


async def _recalculate_rating(db: AsyncIOMotorDatabase, product_id: str) -> None:
    """Store the latest average rating and review count on the product."""
    average, count = 0.0, 0
    async for row in db[REVIEWS_COLLECTION].aggregate(
        [
            {"$match": {"product_id": product_id}},
            {"$group": {"_id": None, "avg": {"$avg": "$rating"}, "count": {"$sum": 1}}},
        ]
    ):
        average, count = round(row["avg"], 2), row["count"]
    await db[PRODUCTS_COLLECTION].update_one(
        {"_id": to_object_id(product_id)},
        {"$set": {"average_rating": average, "review_count": count}},
    )


async def _get_review_or_404(db: AsyncIOMotorDatabase, review_id: str) -> dict:
    review = await db[REVIEWS_COLLECTION].find_one({"_id": to_object_id(review_id, "review id")})
    if review is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Review not found")
    return serialize_doc(review)


async def create_review(db: AsyncIOMotorDatabase, product_id: str, user: dict, data: ReviewCreate) -> dict:
    await get_product_or_404(db, product_id)

    # Business rule: only customers with a DELIVERED order containing this product
    purchased = await db[ORDERS_COLLECTION].find_one(
        {
            "user_id": user["id"],
            "status": OrderStatus.DELIVERED.value,
            "order_items.product_id": product_id,
        }
    )
    if purchased is None:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "You can only review products from your delivered orders",
        )

    doc = new_review_document(product_id, user["id"], user["username"], data.rating, data.comment)
    try:
        result = await db[REVIEWS_COLLECTION].insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(status.HTTP_409_CONFLICT, "You have already reviewed this product")
    await _recalculate_rating(db, product_id)
    doc["_id"] = result.inserted_id
    return serialize_doc(doc)


async def list_reviews(
    db: AsyncIOMotorDatabase, product_id: str, page: int, page_size: int, sort_by: str
) -> dict:
    product = await get_product_or_404(db, product_id)
    sort_options = {
        "newest": [("created_at", -1)],
        "oldest": [("created_at", 1)],
        "highest": [("rating", -1), ("created_at", -1)],
        "lowest": [("rating", 1), ("created_at", -1)],
    }
    query = {"product_id": product_id}
    total = await db[REVIEWS_COLLECTION].count_documents(query)
    cursor = (
        db[REVIEWS_COLLECTION]
        .find(query)
        .sort(sort_options.get(sort_by, sort_options["newest"]))
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    return {
        "items": [serialize_doc(r) async for r in cursor],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": math.ceil(total / page_size) if total else 0,
        "average_rating": product["average_rating"],
        "review_count": product["review_count"],
    }


async def update_review(db: AsyncIOMotorDatabase, review_id: str, user: dict, data: ReviewUpdate) -> dict:
    review = await _get_review_or_404(db, review_id)
    if review["user_id"] != user["id"]:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only edit your own review")
    changes = data.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No fields to update")
    changes["updated_at"] = utc_now()
    await db[REVIEWS_COLLECTION].update_one({"_id": to_object_id(review_id)}, {"$set": changes})
    await _recalculate_rating(db, review["product_id"])
    return await _get_review_or_404(db, review_id)


async def delete_review(db: AsyncIOMotorDatabase, review_id: str, user: dict) -> None:
    """Authors can delete their own review; admins can delete any (moderation)."""
    review = await _get_review_or_404(db, review_id)
    if review["user_id"] != user["id"] and not user["is_admin"]:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only delete your own review")
    await db[REVIEWS_COLLECTION].delete_one({"_id": to_object_id(review_id)})
    await _recalculate_rating(db, review["product_id"])
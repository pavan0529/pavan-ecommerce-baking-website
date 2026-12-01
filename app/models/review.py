"""
Review model ("reviews" collection) and its database operations.

{ "_id", "product_id", "user_id", "username", "rating" (1-5), "comment",
  "helpful_votes": [user_id], "unhelpful_votes": [user_id],
  "helpful_count", "unhelpful_count", "created_at", "updated_at" }
"""

from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError

from app.core.utils import page_result, serialize_doc, skip_for, to_object_id, utc_now
from app.database.connection import ORDERS, PRODUCTS, REVIEWS
from app.models.order import OrderStatus
from app.models.product import get_product_or_404
from app.schemas.review import ReviewCreate, ReviewUpdate


def new_review_document(
    product_id: str, user_id: str, username: str, rating: int, comment: str | None
) -> dict:
    now = utc_now()
    return {
        "product_id": product_id,
        "user_id": user_id,
        "username": username,
        "rating": rating,
        "comment": comment,
        "helpful_votes": [],
        "unhelpful_votes": [],
        "helpful_count": 0,
        "unhelpful_count": 0,
        "created_at": now,
        "updated_at": now,
    }


async def _recalculate_rating(db: AsyncIOMotorDatabase, product_id: str) -> None:
    """Store the latest average rating and review count on the product."""
    average, count = 0.0, 0
    async for row in db[REVIEWS].aggregate(
        [
            {"$match": {"product_id": product_id}},
            {"$group": {"_id": None, "avg": {"$avg": "$rating"}, "count": {"$sum": 1}}},
        ]
    ):
        average, count = round(row["avg"], 2), row["count"]
    await db[PRODUCTS].update_one(
        {"_id": to_object_id(product_id)},
        {"$set": {"average_rating": average, "review_count": count}},
    )


async def _get_review_or_404(db: AsyncIOMotorDatabase, review_id: str) -> dict:
    review = await db[REVIEWS].find_one({"_id": to_object_id(review_id, "review id")})
    if review is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Review not found")
    return serialize_doc(review)


async def create_review(db: AsyncIOMotorDatabase, product_id: str, user: dict, data: ReviewCreate) -> dict:
    await get_product_or_404(db, product_id)

    # Business rule: only customers with a DELIVERED order containing this product
    purchased = await db[ORDERS].find_one(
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
        result = await db[REVIEWS].insert_one(doc)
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
        "most_helpful": [("helpful_count", -1), ("created_at", -1)],
    }
    query = {"product_id": product_id}
    total = await db[REVIEWS].count_documents(query)
    cursor = (
        db[REVIEWS]
        .find(query)
        .sort(sort_options.get(sort_by, sort_options["newest"]))
        .skip(skip_for(page, page_size))
        .limit(page_size)
    )
    items = [serialize_doc(r) async for r in cursor]
    return {
        **page_result(items, total, page, page_size),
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
    await db[REVIEWS].update_one({"_id": to_object_id(review_id)}, {"$set": changes})
    await _recalculate_rating(db, review["product_id"])
    return await _get_review_or_404(db, review_id)


async def delete_review(db: AsyncIOMotorDatabase, review_id: str, user: dict) -> None:
    """Authors can delete their own review; admins can delete any (moderation)."""
    review = await _get_review_or_404(db, review_id)
    if review["user_id"] != user["id"] and not user["is_admin"]:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only delete your own review")
    await db[REVIEWS].delete_one({"_id": to_object_id(review_id)})
    await _recalculate_rating(db, review["product_id"])


async def vote_review(db: AsyncIOMotorDatabase, review_id: str, user: dict, helpful: bool) -> dict:
    """
    Mark a review as helpful or not helpful. Each user has at most one vote
    per review; voting again with the other value switches the vote.
    """
    review = await _get_review_or_404(db, review_id)
    if review["user_id"] == user["id"]:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You cannot vote on your own review")

    add_to, remove_from = (
        ("helpful_votes", "unhelpful_votes") if helpful else ("unhelpful_votes", "helpful_votes")
    )
    oid = to_object_id(review_id)
    await db[REVIEWS].update_one(
        {"_id": oid},
        {"$addToSet": {add_to: user["id"]}, "$pull": {remove_from: user["id"]}},
    )
    # Keep the counts in sync with the voter lists (counts are used for sorting)
    updated = await db[REVIEWS].find_one({"_id": oid})
    await db[REVIEWS].update_one(
        {"_id": oid},
        {
            "$set": {
                "helpful_count": len(updated.get("helpful_votes", [])),
                "unhelpful_count": len(updated.get("unhelpful_votes", [])),
            }
        },
    )
    return await _get_review_or_404(db, review_id)

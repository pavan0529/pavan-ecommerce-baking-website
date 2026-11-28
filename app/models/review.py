"""
Review database model ("reviews" collection).

{ "_id", "product_id", "user_id", "username", "rating" (1-5),
  "comment", "created_at", "updated_at" }
"""

from app.utils.object_id import utc_now

REVIEWS_COLLECTION = "reviews"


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
        "created_at": now,
        "updated_at": now,
    }
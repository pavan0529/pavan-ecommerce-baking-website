"""
Category database model ("categories" collection).

{ "_id", "name" (unique), "description", "created_at", "updated_at" }
"""

from app.utils.object_id import utc_now

CATEGORIES_COLLECTION = "categories"


def new_category_document(name: str, description: str | None) -> dict:
    now = utc_now()
    return {
        "name": name,
        "description": description,
        "created_at": now,
        "updated_at": now,
    }
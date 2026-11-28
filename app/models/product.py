"""
Product database model ("products" collection).

{
    "_id", "name", "description", "price", "sku" (unique),
    "category_id": str,          # id of a document in "categories"
    "stock_quantity": int,
    "images": [str],             # URL paths like /uploads/products/<file>
    "is_active": bool,
    "average_rating": float, "review_count": int,
    "created_by": str,           # id of the admin who created it
    "created_at", "updated_at"
}
"""

from app.utils.object_id import utc_now

PRODUCTS_COLLECTION = "products"


def new_product_document(data: dict, created_by: str) -> dict:
    now = utc_now()
    return {
        **data,
        "images": [],
        "average_rating": 0.0,
        "review_count": 0,
        "created_by": created_by,
        "created_at": now,
        "updated_at": now,
    }
"""
Cart item database model ("cart_items" collection).

One document per product in a user's cart:
{ "_id", "user_id", "product_id", "quantity", "added_at", "updated_at" }
"""

from app.utils.object_id import utc_now

CART_COLLECTION = "cart_items"


def new_cart_item_document(user_id: str, product_id: str, quantity: int) -> dict:
    now = utc_now()
    return {
        "user_id": user_id,
        "product_id": product_id,
        "quantity": quantity,
        "added_at": now,
        "updated_at": now,
    }
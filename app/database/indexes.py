"""
Database indexes.

Indexes make lookups fast and enforce uniqueness (no two users with the
same email, no two products with the same SKU, ...). create_index() is
safe to run many times: if the index exists, MongoDB does nothing.
"""

import logging

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.cart import CART_COLLECTION
from app.models.category import CATEGORIES_COLLECTION
from app.models.order import ORDERS_COLLECTION
from app.models.product import PRODUCTS_COLLECTION
from app.models.review import REVIEWS_COLLECTION
from app.models.user import USERS_COLLECTION

logger = logging.getLogger(__name__)


async def create_indexes(db: AsyncIOMotorDatabase) -> None:
    # Users: unique login identifiers
    await db[USERS_COLLECTION].create_index("email", unique=True)
    await db[USERS_COLLECTION].create_index("username", unique=True)

    # Categories: unique names
    await db[CATEGORIES_COLLECTION].create_index("name", unique=True)

    # Products: unique SKU + fields used for filtering and sorting
    await db[PRODUCTS_COLLECTION].create_index("sku", unique=True)
    await db[PRODUCTS_COLLECTION].create_index("category_id")
    await db[PRODUCTS_COLLECTION].create_index("price")
    await db[PRODUCTS_COLLECTION].create_index([("is_active", 1), ("created_at", -1)])
    await db[PRODUCTS_COLLECTION].create_index("name")

    # Cart: one line per (user, product)
    await db[CART_COLLECTION].create_index(
        [("user_id", 1), ("product_id", 1)], unique=True
    )

    # Orders: customer history and admin filters
    await db[ORDERS_COLLECTION].create_index([("user_id", 1), ("created_at", -1)])
    await db[ORDERS_COLLECTION].create_index("status")

    # Reviews: one review per user per product
    await db[REVIEWS_COLLECTION].create_index(
        [("product_id", 1), ("user_id", 1)], unique=True
    )
    await db[REVIEWS_COLLECTION].create_index([("product_id", 1), ("created_at", -1)])

    logger.info("Database indexes are ready")
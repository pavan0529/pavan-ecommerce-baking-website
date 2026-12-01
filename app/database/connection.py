"""
MongoDB connection, collection names and indexes.

One Motor client is created when the app starts and closed when it stops.
Every request reuses it through get_database().
"""

import logging

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.core.config import settings

logger = logging.getLogger(__name__)

# ---------- Collection names (one place, used everywhere) ----------
USERS = "users"
CATEGORIES = "categories"
PRODUCTS = "products"
CART_ITEMS = "cart_items"
ORDERS = "orders"
REVIEWS = "reviews"


class MongoDB:
    """Holds the single shared client and database objects."""

    client: AsyncIOMotorClient | None = None
    db: AsyncIOMotorDatabase | None = None


mongodb = MongoDB()


async def connect_to_mongo() -> None:
    """Open the connection, confirm the server answers, and create indexes."""
    logger.info("Connecting to MongoDB ...")
    mongodb.client = AsyncIOMotorClient(
        settings.MONGODB_URL,
        serverSelectionTimeoutMS=5000,  # fail fast if MongoDB is not running
    )
    mongodb.db = mongodb.client[settings.DATABASE_NAME]
    await mongodb.client.admin.command("ping")  # raises if MongoDB is unreachable
    await create_indexes(mongodb.db)
    logger.info("Connected to MongoDB database '%s'", settings.DATABASE_NAME)


async def close_mongo_connection() -> None:
    """Close the connection when the app shuts down."""
    if mongodb.client is not None:
        mongodb.client.close()
        logger.info("MongoDB connection closed")


async def ping_database() -> bool:
    """Return True if MongoDB currently responds (used by /health)."""
    try:
        await mongodb.client.admin.command("ping")
        return True
    except Exception:  # noqa: BLE001 - any failure means "not connected"
        return False


def get_database() -> AsyncIOMotorDatabase:
    """FastAPI dependency that returns the active database."""
    if mongodb.db is None:
        raise RuntimeError("Database is not initialised. Did the app start?")
    return mongodb.db


async def create_indexes(db: AsyncIOMotorDatabase) -> None:
    """
    Indexes make lookups fast and block duplicates (same email, same SKU, ...).
    Safe to run on every start: existing indexes are left as they are.
    """
    await db[USERS].create_index("email", unique=True)
    await db[USERS].create_index("username", unique=True)

    await db[CATEGORIES].create_index("name", unique=True)

    await db[PRODUCTS].create_index("sku", unique=True)
    await db[PRODUCTS].create_index("category_id")
    await db[PRODUCTS].create_index("price")
    await db[PRODUCTS].create_index("name")
    await db[PRODUCTS].create_index([("is_active", 1), ("created_at", -1)])

    await db[CART_ITEMS].create_index([("user_id", 1), ("product_id", 1)], unique=True)

    await db[ORDERS].create_index([("user_id", 1), ("created_at", -1)])
    await db[ORDERS].create_index("status")

    await db[REVIEWS].create_index([("product_id", 1), ("user_id", 1)], unique=True)
    await db[REVIEWS].create_index([("product_id", 1), ("created_at", -1)])
    await db[REVIEWS].create_index([("product_id", 1), ("helpful_count", -1)])

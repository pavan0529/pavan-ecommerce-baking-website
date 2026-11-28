"""
MongoDB connection management using Motor (async driver).

One client is created when the app starts and closed when it stops.
Every request reuses that same client through get_database().
"""

import logging

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.core.config import settings

logger = logging.getLogger(__name__)


class MongoDB:
    """Holds the single shared client and database objects."""

    client: AsyncIOMotorClient | None = None
    db: AsyncIOMotorDatabase | None = None


mongodb = MongoDB()


async def connect_to_mongo() -> None:
    """Open the connection and confirm the server answers a ping."""
    logger.info("Connecting to MongoDB ...")
    mongodb.client = AsyncIOMotorClient(
        settings.MONGODB_URL,
        serverSelectionTimeoutMS=5000,  # fail fast if MongoDB is not running
    )
    mongodb.db = mongodb.client[settings.DATABASE_NAME]

    # Raises an exception if MongoDB cannot be reached
    await mongodb.client.admin.command("ping")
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
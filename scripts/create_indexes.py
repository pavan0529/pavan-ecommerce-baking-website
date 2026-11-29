"""
Database setup ("migration") script: creates all indexes.

The app also does this automatically at startup; this script lets you
prepare a fresh database without starting the server.

Run from the project root:  python -m scripts.create_indexes
"""

import asyncio

from motor.motor_asyncio import AsyncIOMotorClient

from app.core.config import settings
from app.database.indexes import create_indexes


async def main() -> None:
    client = AsyncIOMotorClient(settings.MONGODB_URL, serverSelectionTimeoutMS=5000)
    try:
        await create_indexes(client[settings.DATABASE_NAME])
        print(f"Indexes created in database '{settings.DATABASE_NAME}'")
    finally:
        client.close()


if __name__ == "__main__":
    asyncio.run(main())
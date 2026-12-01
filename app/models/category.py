"""
Category model ("categories" collection) and its database operations.

Stored document: { "_id", "name" (unique), "description", "created_at", "updated_at" }
"""

from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError

from app.core.utils import serialize_doc, to_object_id, utc_now
from app.database.connection import CATEGORIES, PRODUCTS
from app.schemas.category import CategoryCreate, CategoryUpdate


async def get_category_or_404(db: AsyncIOMotorDatabase, category_id: str) -> dict:
    category = await db[CATEGORIES].find_one({"_id": to_object_id(category_id, "category id")})
    if category is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Category not found")
    return serialize_doc(category)


async def create_category(db: AsyncIOMotorDatabase, data: CategoryCreate) -> dict:
    now = utc_now()
    doc = {"name": data.name.strip(), "description": data.description,
           "created_at": now, "updated_at": now}
    try:
        result = await db[CATEGORIES].insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Category name already exists")
    doc["_id"] = result.inserted_id
    return serialize_doc(doc)


async def list_categories(db: AsyncIOMotorDatabase) -> list[dict]:
    return [serialize_doc(c) async for c in db[CATEGORIES].find().sort("name", 1)]


async def update_category(db: AsyncIOMotorDatabase, category_id: str, data: CategoryUpdate) -> dict:
    await get_category_or_404(db, category_id)
    changes = data.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No fields to update")
    changes["updated_at"] = utc_now()
    try:
        await db[CATEGORIES].update_one({"_id": to_object_id(category_id)}, {"$set": changes})
    except DuplicateKeyError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Category name already exists")
    return await get_category_or_404(db, category_id)


async def delete_category(db: AsyncIOMotorDatabase, category_id: str) -> None:
    await get_category_or_404(db, category_id)
    if await db[PRODUCTS].count_documents({"category_id": category_id}) > 0:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Category still has products. Move or delete them first."
        )
    await db[CATEGORIES].delete_one({"_id": to_object_id(category_id)})

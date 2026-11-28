"""Business logic for product categories."""

from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError

from app.models.category import CATEGORIES_COLLECTION, new_category_document
from app.models.product import PRODUCTS_COLLECTION
from app.schemas.category import CategoryCreate, CategoryUpdate
from app.utils.object_id import serialize_doc, to_object_id, utc_now


async def get_category_or_404(db: AsyncIOMotorDatabase, category_id: str) -> dict:
    category = await db[CATEGORIES_COLLECTION].find_one(
        {"_id": to_object_id(category_id, "category id")}
    )
    if category is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Category not found")
    return serialize_doc(category)


async def create_category(db: AsyncIOMotorDatabase, data: CategoryCreate) -> dict:
    doc = new_category_document(data.name.strip(), data.description)
    try:
        result = await db[CATEGORIES_COLLECTION].insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Category name already exists")
    doc["_id"] = result.inserted_id
    return serialize_doc(doc)


async def list_categories(db: AsyncIOMotorDatabase) -> list[dict]:
    cursor = db[CATEGORIES_COLLECTION].find().sort("name", 1)
    return [serialize_doc(c) async for c in cursor]


async def update_category(db: AsyncIOMotorDatabase, category_id: str, data: CategoryUpdate) -> dict:
    await get_category_or_404(db, category_id)
    changes = data.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No fields to update")
    changes["updated_at"] = utc_now()
    try:
        await db[CATEGORIES_COLLECTION].update_one(
            {"_id": to_object_id(category_id)}, {"$set": changes}
        )
    except DuplicateKeyError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Category name already exists")
    return await get_category_or_404(db, category_id)


async def delete_category(db: AsyncIOMotorDatabase, category_id: str) -> None:
    await get_category_or_404(db, category_id)
    if await db[PRODUCTS_COLLECTION].count_documents({"category_id": category_id}) > 0:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Category still has products. Move or delete them first.",
        )
    await db[CATEGORIES_COLLECTION].delete_one({"_id": to_object_id(category_id)})
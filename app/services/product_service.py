"""Business logic for products (admin management + public browsing)."""

import math
import re

from fastapi import HTTPException, UploadFile, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError

from app.models.cart import CART_COLLECTION
from app.models.product import PRODUCTS_COLLECTION, new_product_document
from app.schemas.product import ProductCreate, ProductUpdate
from app.services.category_service import get_category_or_404
from app.utils.file_handler import delete_product_image, save_product_image
from app.utils.object_id import serialize_doc, to_object_id, utc_now

MAX_IMAGES_PER_PRODUCT = 10


async def get_product_or_404(
    db: AsyncIOMotorDatabase, product_id: str, only_active: bool = False
) -> dict:
    query: dict = {"_id": to_object_id(product_id, "product id")}
    if only_active:
        query["is_active"] = True
    product = await db[PRODUCTS_COLLECTION].find_one(query)
    if product is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Product not found")
    return serialize_doc(product)


# ---------------- Admin ----------------
async def create_product(db: AsyncIOMotorDatabase, data: ProductCreate, admin_id: str) -> dict:
    await get_category_or_404(db, data.category_id)
    fields = data.model_dump()
    fields["sku"] = fields["sku"].upper()
    doc = new_product_document(fields, created_by=admin_id)
    try:
        result = await db[PRODUCTS_COLLECTION].insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(status.HTTP_409_CONFLICT, f"SKU '{fields['sku']}' already exists")
    doc["_id"] = result.inserted_id
    return serialize_doc(doc)


async def update_product(db: AsyncIOMotorDatabase, product_id: str, data: ProductUpdate) -> dict:
    await get_product_or_404(db, product_id)
    changes = data.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No fields to update")
    if "category_id" in changes:
        await get_category_or_404(db, changes["category_id"])
    if "sku" in changes:
        changes["sku"] = changes["sku"].upper()
    changes["updated_at"] = utc_now()
    try:
        await db[PRODUCTS_COLLECTION].update_one(
            {"_id": to_object_id(product_id)}, {"$set": changes}
        )
    except DuplicateKeyError:
        raise HTTPException(status.HTTP_409_CONFLICT, "SKU already exists")
    return await get_product_or_404(db, product_id)


async def delete_product(db: AsyncIOMotorDatabase, product_id: str) -> None:
    product = await get_product_or_404(db, product_id)
    for image_url in product.get("images", []):
        delete_product_image(image_url)
    # Remove it from every cart; past orders keep their own copy of the details
    await db[CART_COLLECTION].delete_many({"product_id": product_id})
    await db[PRODUCTS_COLLECTION].delete_one({"_id": to_object_id(product_id)})


async def add_images(db: AsyncIOMotorDatabase, product_id: str, files: list[UploadFile]) -> dict:
    product = await get_product_or_404(db, product_id)
    if len(product["images"]) + len(files) > MAX_IMAGES_PER_PRODUCT:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"A product can have at most {MAX_IMAGES_PER_PRODUCT} images",
        )

    saved: list[str] = []
    try:
        for file in files:
            saved.append(await save_product_image(file))
    except HTTPException:
        for url in saved:  # one bad file -> undo the ones already saved
            delete_product_image(url)
        raise

    await db[PRODUCTS_COLLECTION].update_one(
        {"_id": to_object_id(product_id)},
        {"$push": {"images": {"$each": saved}}, "$set": {"updated_at": utc_now()}},
    )
    return await get_product_or_404(db, product_id)


async def remove_image(db: AsyncIOMotorDatabase, product_id: str, filename: str) -> dict:
    product = await get_product_or_404(db, product_id)
    match = next((url for url in product["images"] if url.endswith("/" + filename)), None)
    if match is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Image not found on this product")
    delete_product_image(match)
    await db[PRODUCTS_COLLECTION].update_one(
        {"_id": to_object_id(product_id)},
        {"$pull": {"images": match}, "$set": {"updated_at": utc_now()}},
    )
    return await get_product_or_404(db, product_id)


# ---------------- Listing (shared by admin and public) ----------------
async def list_products(
    db: AsyncIOMotorDatabase,
    *,
    page: int,
    page_size: int,
    search: str | None = None,
    category_id: str | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    sort_by: str = "newest",
    only_active: bool = True,
) -> dict:
    query: dict = {}
    if only_active:
        query["is_active"] = True
    if search:
        pattern = re.escape(search.strip())  # escape so user text is not treated as regex
        query["$or"] = [
            {"name": {"$regex": pattern, "$options": "i"}},
            {"description": {"$regex": pattern, "$options": "i"}},
        ]
    if category_id:
        to_object_id(category_id, "category id")
        query["category_id"] = category_id
    if min_price is not None or max_price is not None:
        if min_price is not None and max_price is not None and min_price > max_price:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "min_price cannot exceed max_price")
        price_filter: dict = {}
        if min_price is not None:
            price_filter["$gte"] = min_price
        if max_price is not None:
            price_filter["$lte"] = max_price
        query["price"] = price_filter

    sort_options = {
        "newest": [("created_at", -1)],
        "price_asc": [("price", 1)],
        "price_desc": [("price", -1)],
        "rating": [("average_rating", -1)],
        "name": [("name", 1)],
    }
    sort = sort_options.get(sort_by, sort_options["newest"])

    collection = db[PRODUCTS_COLLECTION]
    total = await collection.count_documents(query)
    cursor = collection.find(query).sort(sort).skip((page - 1) * page_size).limit(page_size)
    items = [serialize_doc(p) async for p in cursor]

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": math.ceil(total / page_size) if total else 0,
    }
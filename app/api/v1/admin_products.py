"""Admin product management, including image upload. Every route needs an admin token."""

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.security import get_current_admin
from app.database.connection import get_database
from app.schemas.product import ProductCreate, ProductListResponse, ProductResponse, ProductUpdate
from app.models import product as product_service

# The admin dependency on the router protects every endpoint below
router = APIRouter(
    prefix="/admin/products",
    tags=["Admin - Products"],
    dependencies=[Depends(get_current_admin)],
)


@router.post("", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def create_product(
    data: ProductCreate,
    admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    return await product_service.create_product(db, data, admin_id=admin["id"])


@router.get("", response_model=ProductListResponse)
async def list_all_products(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(None, max_length=100),
    category_id: str | None = None,
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """All products, including inactive ones."""
    return await product_service.list_products(
        db, page=page, page_size=page_size, search=search,
        category_id=category_id, only_active=False,
    )


@router.get("/{product_id}", response_model=ProductResponse)
async def get_product(product_id: str, db: AsyncIOMotorDatabase = Depends(get_database)):
    return await product_service.get_product_or_404(db, product_id)


@router.put("/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: str, data: ProductUpdate, db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Send only the fields you want to change."""
    return await product_service.update_product(db, product_id, data)


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(product_id: str, db: AsyncIOMotorDatabase = Depends(get_database)):
    await product_service.delete_product(db, product_id)


@router.post("/{product_id}/images", response_model=ProductResponse)
async def upload_images(
    product_id: str,
    files: list[UploadFile] = File(
        ...,
        description="One or more JPG/PNG/WEBP images",
        # format=binary makes Swagger UI show a "Choose File" button
        json_schema_extra={"items": {"type": "string", "format": "binary"}},
    ),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Upload one or more images (max 5 MB each, max 10 per product)."""
    return await product_service.add_images(db, product_id, files)


@router.delete("/{product_id}/images/{filename}", response_model=ProductResponse)
async def delete_image(
    product_id: str, filename: str, db: AsyncIOMotorDatabase = Depends(get_database)
):
    """Delete one image. `filename` is the last part of the image URL."""
    return await product_service.remove_image(db, product_id, filename)

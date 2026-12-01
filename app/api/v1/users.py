"""User profile endpoints (customer) and user management (admin)."""

from fastapi import APIRouter, Depends, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.security import get_current_admin, get_current_user
from app.database.connection import get_database
from app.schemas.user import UserResponse, UserUpdate
from app.models import user as user_service

router = APIRouter(prefix="/users", tags=["Users"])


@router.put("/me", response_model=UserResponse)
async def update_my_profile(
    data: UserUpdate,
    current_user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Update your own full name and/or password."""
    return await user_service.update_profile(db, current_user["id"], data)


@router.get("", response_model=list[UserResponse])
async def list_all_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    _admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Admin only: list all registered users."""
    return await user_service.list_users(db, skip, limit)


@router.patch("/{user_id}/status", response_model=UserResponse)
async def change_user_status(
    user_id: str,
    is_active: bool = Query(..., description="false = deactivate, true = activate"),
    _admin: dict = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Admin only: activate or deactivate a user account."""
    return await user_service.set_user_active(db, user_id, is_active)

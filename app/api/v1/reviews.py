"""Product reviews and ratings."""

from fastapi import APIRouter, Depends, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.security import get_current_user
from app.database.connection import get_database
from app.schemas.review import (
    ReviewCreate,
    ReviewListResponse,
    ReviewResponse,
    ReviewUpdate,
    ReviewVote,
)
from app.models import review as review_service

router = APIRouter(tags=["Reviews"])


@router.post(
    "/products/{product_id}/reviews",
    response_model=ReviewResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_review(
    product_id: str,
    data: ReviewCreate,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Only customers whose order with this product was delivered can review it."""
    return await review_service.create_review(db, product_id, user, data)


@router.get("/products/{product_id}/reviews", response_model=ReviewListResponse)
async def product_reviews(
    product_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    sort_by: str = Query("newest", pattern="^(newest|oldest|highest|lowest|most_helpful)$"),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    return await review_service.list_reviews(db, product_id, page, page_size, sort_by)


@router.put("/reviews/{review_id}", response_model=ReviewResponse)
async def edit_review(
    review_id: str,
    data: ReviewUpdate,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Edit your own review."""
    return await review_service.update_review(db, review_id, user, data)


@router.delete("/reviews/{review_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_review(
    review_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Delete your own review. Admins can delete any review (moderation)."""
    await review_service.delete_review(db, review_id, user)


@router.post("/reviews/{review_id}/vote", response_model=ReviewResponse)
async def vote_on_review(
    review_id: str,
    data: ReviewVote,
    user: dict = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
):
    """Mark another customer's review as helpful (true) or not helpful (false)."""
    return await review_service.vote_review(db, review_id, user, data.helpful)

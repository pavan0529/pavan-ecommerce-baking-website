from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import PaginatedResponse


class ReviewCreate(BaseModel):
    rating: int = Field(..., ge=1, le=5, description="Stars from 1 to 5")
    comment: str | None = Field(default=None, max_length=1000)


class ReviewUpdate(BaseModel):
    rating: int | None = Field(default=None, ge=1, le=5)
    comment: str | None = Field(default=None, max_length=1000)


class ReviewVote(BaseModel):
    helpful: bool = Field(..., description="true = helpful, false = not helpful")


class ReviewResponse(BaseModel):
    id: str
    product_id: str
    user_id: str
    username: str
    rating: int
    comment: str | None = None
    helpful_count: int = 0
    unhelpful_count: int = 0
    created_at: datetime
    updated_at: datetime


class ReviewListResponse(PaginatedResponse):
    average_rating: float
    review_count: int
    items: list[ReviewResponse]

"""User request/response schemas (what the API accepts and returns)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    email: EmailStr
    username: str = Field(
        ..., min_length=3, max_length=30, pattern=r"^[a-zA-Z0-9_]+$"
    )
    password: str = Field(..., min_length=8, max_length=72)
    full_name: str | None = Field(default=None, max_length=100)
    # Optional: only users who know ADMIN_REGISTRATION_KEY become admins
    admin_key: str | None = Field(default=None, description="Secret key to register as admin")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "email": "pavan@example.com",
                "username": "pavan",
                "password": "StrongPass123",
                "full_name": "Pavan Sai Teja",
            }
        }
    )


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=100)
    password: str | None = Field(default=None, min_length=8, max_length=72)


class UserResponse(BaseModel):
    """Notice: there is NO password field here, so it can never leak."""

    id: str
    email: EmailStr
    username: str
    full_name: str | None = None
    is_active: bool
    is_admin: bool
    created_at: datetime
    updated_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int

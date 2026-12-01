"""
User model ("users" collection) and its database operations.

Stored document:
{ "_id", "email" (unique), "username" (unique), "hashed_password",
  "full_name", "is_active", "is_admin", "created_at", "updated_at" }

The hashed password is stored but NEVER returned: the response schema
(app/schemas/user.py) has no password field.
"""

import secrets

from bson import ObjectId
from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError

from app.core.config import settings
from app.core.security import hash_password, verify_password
from app.core.utils import serialize_doc, to_object_id, utc_now
from app.database.connection import USERS
from app.schemas.user import UserCreate, UserUpdate


def new_user_document(
    email: str, username: str, hashed_password: str, full_name: str | None, is_admin: bool
) -> dict:
    now = utc_now()
    return {
        "email": email.lower(),
        "username": username,
        "hashed_password": hashed_password,
        "full_name": full_name,
        "is_active": True,
        "is_admin": is_admin,
        "created_at": now,
        "updated_at": now,
    }


async def register_user(db: AsyncIOMotorDatabase, data: UserCreate) -> dict:
    # Duplicate checks give a clear message (the unique index is the final guard)
    if await db[USERS].find_one({"email": data.email.lower()}):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email is already registered")
    if await db[USERS].find_one({"username": data.username}):
        raise HTTPException(status.HTTP_409_CONFLICT, "Username is already taken")

    # Becoming an admin requires the secret key from .env
    is_admin = False
    if data.admin_key is not None:
        if not secrets.compare_digest(data.admin_key, settings.ADMIN_REGISTRATION_KEY):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Invalid admin registration key")
        is_admin = True

    doc = new_user_document(
        data.email, data.username, hash_password(data.password), data.full_name, is_admin
    )
    try:
        result = await db[USERS].insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email or username already exists")
    doc["_id"] = result.inserted_id
    return serialize_doc(doc)


async def authenticate_user(db: AsyncIOMotorDatabase, identifier: str, password: str) -> dict | None:
    """Login with either email or username. Returns the user or None."""
    user = await db[USERS].find_one(
        {"$or": [{"email": identifier.lower()}, {"username": identifier}]}
    )
    if user is None or not verify_password(password, user["hashed_password"]):
        return None
    return serialize_doc(user)


async def update_profile(db: AsyncIOMotorDatabase, user_id: str, data: UserUpdate) -> dict:
    changes = data.model_dump(exclude_unset=True)
    if "password" in changes:
        changes["hashed_password"] = hash_password(changes.pop("password"))
    if not changes:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No fields to update")
    changes["updated_at"] = utc_now()
    await db[USERS].update_one({"_id": ObjectId(user_id)}, {"$set": changes})
    return serialize_doc(await db[USERS].find_one({"_id": ObjectId(user_id)}))


async def list_users(db: AsyncIOMotorDatabase, skip: int, limit: int) -> list[dict]:
    cursor = db[USERS].find().sort("created_at", -1).skip(skip).limit(limit)
    return [serialize_doc(u) async for u in cursor]


async def set_user_active(db: AsyncIOMotorDatabase, user_id: str, is_active: bool) -> dict:
    result = await db[USERS].find_one_and_update(
        {"_id": to_object_id(user_id, "user id")},
        {"$set": {"is_active": is_active, "updated_at": utc_now()}},
        return_document=True,
    )
    if result is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return serialize_doc(result)

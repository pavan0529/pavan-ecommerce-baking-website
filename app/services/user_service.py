"""Business logic for users: registration, login and profile updates."""

import secrets

from bson import ObjectId
from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError

from app.core.config import settings
from app.core.security import hash_password, verify_password
from app.models.user import USERS_COLLECTION, new_user_document
from app.schemas.user import UserCreate, UserUpdate
from app.utils.object_id import serialize_doc, to_object_id, utc_now


async def register_user(db: AsyncIOMotorDatabase, data: UserCreate) -> dict:
    users = db[USERS_COLLECTION]

    # Duplicate checks give a clear message (the unique index is the final guard)
    if await users.find_one({"email": data.email.lower()}):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email is already registered")
    if await users.find_one({"username": data.username}):
        raise HTTPException(status.HTTP_409_CONFLICT, "Username is already taken")

    # Admin registration requires the secret key from .env
    is_admin = False
    if data.admin_key is not None:
        if not secrets.compare_digest(data.admin_key, settings.ADMIN_REGISTRATION_KEY):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Invalid admin registration key")
        is_admin = True

    doc = new_user_document(
        email=data.email,
        username=data.username,
        hashed_password=hash_password(data.password),
        full_name=data.full_name,
        is_admin=is_admin,
    )
    try:
        result = await users.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email or username already exists")

    doc["_id"] = result.inserted_id
    return serialize_doc(doc)


async def authenticate_user(
    db: AsyncIOMotorDatabase, identifier: str, password: str
) -> dict | None:
    """Login with either email or username. Returns the user or None."""
    user = await db[USERS_COLLECTION].find_one(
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
    await db[USERS_COLLECTION].update_one({"_id": ObjectId(user_id)}, {"$set": changes})
    return serialize_doc(await db[USERS_COLLECTION].find_one({"_id": ObjectId(user_id)}))


async def list_users(db: AsyncIOMotorDatabase, skip: int, limit: int) -> list[dict]:
    cursor = db[USERS_COLLECTION].find().sort("created_at", -1).skip(skip).limit(limit)
    return [serialize_doc(u) async for u in cursor]


async def set_user_active(db: AsyncIOMotorDatabase, user_id: str, is_active: bool) -> dict:
    oid = to_object_id(user_id, "user id")
    result = await db[USERS_COLLECTION].find_one_and_update(
        {"_id": oid},
        {"$set": {"is_active": is_active, "updated_at": utc_now()}},
        return_document=True,
    )
    if result is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return serialize_doc(result)
"""
User database model.

Schemas (app/schemas) describe what the API accepts and returns.
Models (this folder) describe what is actually stored in MongoDB.

Stored document in the "users" collection:
{
    "_id": ObjectId,
    "email": str,               # unique
    "username": str,            # unique
    "hashed_password": str,     # bcrypt hash, NEVER returned by the API
    "full_name": str | None,
    "is_active": bool,
    "is_admin": bool,
    "created_at": datetime,
    "updated_at": datetime
}
"""

from app.utils.object_id import utc_now

USERS_COLLECTION = "users"


def new_user_document(
    email: str,
    username: str,
    hashed_password: str,
    full_name: str | None,
    is_admin: bool = False,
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
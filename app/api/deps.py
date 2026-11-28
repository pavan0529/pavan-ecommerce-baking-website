"""
Reusable FastAPI dependencies.

Adding `current_user: dict = Depends(get_current_user)` to an endpoint
makes it require a valid JWT. `Depends(get_current_admin)` additionally
requires the user to be an admin. This is FastAPI's version of an
"admin-only decorator / middleware".
"""

from bson import ObjectId
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.security import decode_access_token
from app.database.connection import get_database
from app.models.user import USERS_COLLECTION
from app.utils.object_id import serialize_doc

# Tells Swagger where to get a token (enables the "Authorize" button)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> dict:
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    user_id = decode_access_token(token)
    if user_id is None or not ObjectId.is_valid(user_id):
        raise credentials_error

    user = await db[USERS_COLLECTION].find_one({"_id": ObjectId(user_id)})
    if user is None:
        raise credentials_error
    if not user.get("is_active", False):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Inactive user")

    return serialize_doc(user)


async def get_current_admin(current_user: dict = Depends(get_current_user)) -> dict:
    if not current_user.get("is_admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return current_user
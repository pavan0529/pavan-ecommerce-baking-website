"""
Security: password hashing, JWT tokens and the login checks used by endpoints.

- We never store plain passwords. bcrypt turns "mypassword" into a one-way
  hash; at login we hash the typed password and compare.
- A JWT has 3 parts: header.payload.signature. The signature is made with
  SECRET_KEY, so nobody can change the payload without the key.
- get_current_user / get_current_admin are FastAPI dependencies. Adding
  `Depends(get_current_admin)` to a route makes it admin-only.
"""

from datetime import datetime, timedelta, timezone

from bson import ObjectId
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from motor.motor_asyncio import AsyncIOMotorDatabase
from passlib.context import CryptContext

from app.core.config import settings
from app.core.utils import serialize_doc
from app.database.connection import USERS, get_database

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Tells Swagger where to get a token (enables the "Authorize" button)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


# ---------- Passwords ----------
def hash_password(plain_password: str) -> str:
    return pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


# ---------- JWT ----------
def create_access_token(user_id: str) -> str:
    """Create a signed JWT. 'sub' (subject) holds the user's id."""
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {"sub": user_id, "exp": expire, "type": "access"}
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> str | None:
    """Return the user id inside a valid token, or None if invalid/expired."""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        return None
    if payload.get("type") != "access":
        return None
    return payload.get("sub")


# ---------- Login checks (dependencies) ----------
async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> dict:
    """Return the logged-in user, or 401 if the token is missing/invalid."""
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    user_id = decode_access_token(token)
    if user_id is None or not ObjectId.is_valid(user_id):
        raise credentials_error

    user = await db[USERS].find_one({"_id": ObjectId(user_id)})
    if user is None:
        raise credentials_error
    if not user.get("is_active", False):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Inactive user")
    return serialize_doc(user)


async def get_current_admin(current_user: dict = Depends(get_current_user)) -> dict:
    """Return the logged-in user only if they are an admin, otherwise 403."""
    if not current_user.get("is_admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin privileges required")
    return current_user

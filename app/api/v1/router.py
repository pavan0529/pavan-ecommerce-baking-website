"""
Combines every endpoint router of API version 1.

All routes added here are served under the /api/v1 prefix (see main.py).
New routers will be registered here as we build each module.
"""

from fastapi import APIRouter

from app.api.v1.endpoints import auth, users

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
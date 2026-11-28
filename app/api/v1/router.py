"""
Combines every endpoint router of API version 1.

All routes added here are served under the /api/v1 prefix (see main.py).
New routers will be registered here as we build each module.
"""

from fastapi import APIRouter

from app.api.v1.endpoints import admin_products, auth, categories, products, users

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(categories.router)
api_router.include_router(admin_products.router)
api_router.include_router(products.router)
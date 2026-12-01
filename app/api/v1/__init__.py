"""
API version 1: combines every route file into one `api_router`.

main.py serves everything here under the /api/v1 prefix.
"""

from fastapi import APIRouter

from app.api.v1 import (
    admin_orders,
    admin_products,
    auth,
    cart,
    categories,
    orders,
    products,
    reviews,
    users,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(categories.router)
api_router.include_router(admin_products.router)
api_router.include_router(products.router)
api_router.include_router(reviews.router)
api_router.include_router(cart.router)
api_router.include_router(orders.router)
api_router.include_router(admin_orders.router)

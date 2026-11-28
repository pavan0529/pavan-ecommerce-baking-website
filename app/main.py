"""
Application entry point.

Run with:  uvicorn app.main:app --reload
"""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import api_router
from app.core.config import settings
from app.database.connection import (
    close_mongo_connection,
    connect_to_mongo,
    get_database,
    ping_database,
)
from app.database.indexes import create_indexes

# ---------- Logging ----------
logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
# Motor/PyMongo are very chatty at DEBUG level; keep them quiet
logging.getLogger("pymongo").setLevel(logging.WARNING)
logger = logging.getLogger("app")


# ---------- Startup / shutdown ----------
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Code before 'yield' runs at startup, code after it runs at shutdown."""
    await connect_to_mongo()
    await create_indexes(get_database())
    Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    logger.info("%s v%s started", settings.APP_NAME, settings.APP_VERSION)
    yield
    await close_mongo_connection()


# Descriptions shown for each section in Swagger UI
tags_metadata = [
    {"name": "Health", "description": "Service and database status."},
    {"name": "Authentication", "description": "Register, log in (get a JWT) and view your profile."},
    {"name": "Users", "description": "Update your profile. Admins can manage users."},
    {"name": "Categories", "description": "Product categories. Changes require an admin token."},
    {"name": "Admin - Products", "description": "Admin only: product CRUD and image uploads."},
    {"name": "Products", "description": "Public product browsing, search and filters."},
    {"name": "Reviews", "description": "Ratings and reviews from verified buyers."},
    {"name": "Cart", "description": "The logged-in user's shopping cart."},
    {"name": "Orders", "description": "Place orders from the cart and view order history."},
    {"name": "Admin - Orders", "description": "Admin only: manage all orders and view analytics."},
]

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Backend API for a baking e-commerce website built with FastAPI and MongoDB.\n\n"
        "**How to authenticate in Swagger:** register at `POST /api/v1/auth/register`, "
        "then click **Authorize** and log in with your email/username and password."
    ),
    openapi_tags=tags_metadata,
    lifespan=lifespan,
    swagger_ui_parameters={"persistAuthorization": True},
)

# ---------- CORS ----------
# Allows the listed frontend origins to call this API from a browser
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------- Global error handler ----------
@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Log unexpected errors and return a clean 500 instead of a stack trace."""
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error"},
    )


# ---------- Routers ----------
app.include_router(api_router, prefix="/api/v1")

# ---------- Static files (product images) ----------
# A file saved as uploads/products/abc.jpg is served at /uploads/products/abc.jpg
# Missing files automatically return 404.
Path("uploads").mkdir(exist_ok=True)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")


# ---------- Basic endpoints ----------
@app.get("/", tags=["Health"])
async def root():
    return {"message": f"Welcome to {settings.APP_NAME}", "docs": "/docs"}


@app.get("/health", tags=["Health"])
async def health_check():
    """Shows whether the API and MongoDB are working."""
    db_ok = await ping_database()
    return JSONResponse(
        status_code=status.HTTP_200_OK if db_ok else status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "status": "healthy" if db_ok else "unhealthy",
            "app": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "database": "connected" if db_ok else "disconnected",
        },
    )
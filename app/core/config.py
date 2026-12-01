"""
Application configuration.

All settings are read from the .env file (or real environment variables)
using python-decouple. Nothing secret is hardcoded in the source code.
"""

from decouple import Csv, config


class Settings:
    """Holds every configurable value of the application in one place."""

    # --- General app info ---
    APP_NAME: str = config("APP_NAME", default="Pavan E-commerce Baking Website")
    APP_VERSION: str = config("APP_VERSION", default="1.0.0")
    DEBUG: bool = config("DEBUG", default=False, cast=bool)

    # --- MongoDB ---
    MONGODB_URL: str = config("MONGODB_URL", default="mongodb://localhost:27017")
    DATABASE_NAME: str = config("DATABASE_NAME", default="pavan_baking_db")

    # --- JWT / security (no defaults for secrets: the app must fail if missing) ---
    SECRET_KEY: str = config("SECRET_KEY")
    ALGORITHM: str = config("ALGORITHM", default="HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = config(
        "ACCESS_TOKEN_EXPIRE_MINUTES", default=60, cast=int
    )

    # Secret key a user must supply at registration to become an admin
    ADMIN_REGISTRATION_KEY: str = config("ADMIN_REGISTRATION_KEY")

    # --- CORS: comma-separated list of allowed frontend origins ---
    CORS_ORIGINS: list[str] = config(
        "CORS_ORIGINS", default="http://localhost:3000", cast=Csv()
    )

    # --- File uploads ---
    UPLOAD_DIR: str = config("UPLOAD_DIR", default="uploads/products")
    MAX_IMAGE_SIZE_MB: int = config("MAX_IMAGE_SIZE_MB", default=5, cast=int)

    # --- Orders: tax rate as a decimal (0.05 = 5%) ---
    TAX_RATE: float = config("TAX_RATE", default=0.05, cast=float)


# Single shared instance imported everywhere: `from app.core.config import settings`
settings = Settings()

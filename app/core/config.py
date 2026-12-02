"""
Application configuration.

All settings are read from the .env file (or real environment variables)
using python-decouple. Nothing is hardcoded in the source code: every value must be in .env.
"""

from decouple import Csv, config


class Settings:
    """Holds every configurable value of the application in one place."""

    # --- General app info ---
    APP_NAME: str = config("APP_NAME")
    APP_VERSION: str = config("APP_VERSION")
    DEBUG: bool = config("DEBUG", cast=bool)

    # --- MongoDB ---
    MONGODB_URL: str = config("MONGODB_URL")
    DATABASE_NAME: str = config("DATABASE_NAME")

    # --- JWT / security ---
    SECRET_KEY: str = config("SECRET_KEY")
    ALGORITHM: str = config("ALGORITHM")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = config(
        "ACCESS_TOKEN_EXPIRE_MINUTES", cast=int
    )

    # Secret key a user must supply at registration to become an admin
    ADMIN_REGISTRATION_KEY: str = config("ADMIN_REGISTRATION_KEY")

    # --- CORS: comma-separated list of allowed frontend origins ---
    CORS_ORIGINS: list[str] = config(
        "CORS_ORIGINS", cast=Csv()
    )

    # --- File uploads ---
    UPLOAD_DIR: str = config("UPLOAD_DIR")
    MAX_IMAGE_SIZE_MB: int = config("MAX_IMAGE_SIZE_MB", cast=int)

    # --- Orders: tax rate as a decimal (0.05 = 5%) ---
    TAX_RATE: float = config("TAX_RATE", cast=float)


# Single shared instance imported everywhere: `from app.core.config import settings`
settings = Settings()

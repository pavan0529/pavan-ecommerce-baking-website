"""
Safe image upload handling.

Security checks:
1. Extension must be .jpg / .jpeg / .png / .webp
2. Declared content type must be an image type we allow
3. The file's first bytes ("magic numbers") must really be an image,
   so a renamed .exe or script is rejected
4. Size limit from MAX_IMAGE_SIZE_MB
5. We generate our own random filename (never trust the user's name)
"""

import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

from app.core.config import settings

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}

UPLOAD_PATH = Path(settings.UPLOAD_DIR)
URL_PREFIX = "/" + settings.UPLOAD_DIR.strip("/").replace("\\", "/")


def _looks_like_image(data: bytes) -> bool:
    return (
        data.startswith(b"\xff\xd8\xff")  # JPEG
        or data.startswith(b"\x89PNG\r\n\x1a\n")  # PNG
        or (data[:4] == b"RIFF" and data[8:12] == b"WEBP")  # WEBP
    )


async def save_product_image(file: UploadFile) -> str:
    """Validate and store one image. Returns its public URL path."""
    extension = Path(file.filename or "").suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"'{file.filename}': only {', '.join(sorted(ALLOWED_EXTENSIONS))} files are allowed",
        )
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, f"'{file.filename}': invalid content type {file.content_type}"
        )

    max_bytes = settings.MAX_IMAGE_SIZE_MB * 1024 * 1024
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            f"'{file.filename}' is larger than {settings.MAX_IMAGE_SIZE_MB} MB",
        )
    if not data or not _looks_like_image(data):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, f"'{file.filename}' is not a valid image file"
        )

    UPLOAD_PATH.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}{extension}"
    (UPLOAD_PATH / filename).write_bytes(data)
    return f"{URL_PREFIX}/{filename}"


def delete_product_image(image_url: str) -> None:
    """Remove an image file from disk (ignore if it is already gone)."""
    filename = Path(image_url).name  # .name blocks paths like ../../secret
    file_path = UPLOAD_PATH / filename
    if file_path.is_file():
        file_path.unlink()

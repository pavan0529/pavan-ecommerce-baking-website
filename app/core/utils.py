"""Small helpers shared across the app: ObjectId handling, UTC time, pagination."""

import math
from datetime import datetime, timezone

from bson import ObjectId
from fastapi import HTTPException, status


def to_object_id(value: str, name: str = "id") -> ObjectId:
    """
    Convert a string from the URL/body into a MongoDB ObjectId.
    Returns HTTP 400 instead of crashing when the string is not valid.
    """
    if not ObjectId.is_valid(value):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Invalid {name}: '{value}'")
    return ObjectId(value)


def serialize_doc(doc: dict | None) -> dict | None:
    """Turn MongoDB's '_id' (ObjectId) into a plain string 'id' for API responses."""
    if doc is None:
        return None
    doc = dict(doc)
    doc["id"] = str(doc.pop("_id"))
    return doc


def utc_now() -> datetime:
    """Current time in UTC (always store UTC in the database)."""
    return datetime.now(timezone.utc)


def skip_for(page: int, page_size: int) -> int:
    """How many documents to skip to reach the requested page (pages start at 1)."""
    return (page - 1) * page_size


def page_result(items: list[dict], total: int, page: int, page_size: int) -> dict:
    """Build the standard paginated response body."""
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": math.ceil(total / page_size) if total else 0,
    }

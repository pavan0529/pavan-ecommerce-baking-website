"""Helpers for MongoDB ObjectId handling."""

from datetime import datetime, timezone

from bson import ObjectId
from fastapi import HTTPException, status


def to_object_id(value: str, name: str = "id") -> ObjectId:
    """
    Convert a string from the URL/body into an ObjectId.
    Returns HTTP 400 instead of crashing when the string is not valid.
    """
    if not ObjectId.is_valid(value):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {name}: '{value}'",
        )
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
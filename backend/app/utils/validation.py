import fastapi
from bson import ObjectId
from bson.errors import InvalidId
from typing import Any


def validate_object_id(
    id_val: Any,
    field_name: str = "ID",
    status_code: int = fastapi.status.HTTP_400_BAD_REQUEST,
    error_detail: str | None = None,
) -> ObjectId:
    """
    Validate and convert an identifier to ``bson.ObjectId``.
    - Accepts ``None`` → 400 with *field required* message.
    - Accepts real ``ObjectId`` instances.
    - Accepts mock objects with ``is_valid`` attribute (e.g., MockObjectId).
    - Accepts strings that are valid 24‑hex ObjectId values.
    - For any other value raises ``fastapi.HTTPException`` using the supplied
      ``status_code`` and ``error_detail`` (or a generic message).
    """
    if id_val is None:
        raise fastapi.HTTPException(
            status_code=status_code,
            detail=error_detail or f"{field_name} is required",
        )

    # Fast‑path: already a real ObjectId instance
    if isinstance(id_val, ObjectId):
        return id_val

    # Support mock objects that expose ``is_valid`` (e.g., MockObjectId)
    if hasattr(id_val, "is_valid") and callable(getattr(id_val, "is_valid")):
        try:
            if ObjectId.is_valid(str(id_val)):
                return id_val  # type: ignore[return-value]
        except Exception:
            pass  # fall through to error handling

    # At this point we expect a string representation.
    if not isinstance(id_val, str):
        raise fastapi.HTTPException(
            status_code=status_code,
            detail=error_detail or f"Invalid {field_name} format",
        )

    # Validate the hex string.
    if not ObjectId.is_valid(id_val):
        raise fastapi.HTTPException(
            status_code=status_code,
            detail=error_detail or f"Invalid {field_name} format",
        )

    # Convert to a real ObjectId; any conversion error is wrapped.
    try:
        return ObjectId(id_val)
    except (InvalidId, TypeError, ValueError):
        raise fastapi.HTTPException(
            status_code=status_code,
            detail=error_detail or f"Invalid {field_name} format",
        )

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException, status


def validate_object_id(
    id_val: str | ObjectId | None,
    field_name: str = "ID",
    status_code: int = status.HTTP_400_BAD_REQUEST,
    error_detail: str | None = None,
) -> ObjectId:
    """
    Validates and converts a value to a BSON ObjectId.
    Raises an HTTPException with the specified status code if the ID is invalid or missing,
    preventing unhandled server errors (bson.errors.InvalidId).
    """
    if id_val is None:
        raise HTTPException(
            status_code=status_code,
            detail=error_detail or f"{field_name} is required",
        )

    if isinstance(id_val, ObjectId):
        return id_val

    if not isinstance(id_val, str) or not ObjectId.is_valid(id_val):
        raise HTTPException(
            status_code=status_code,
            detail=error_detail or f"Invalid {field_name} format",
        )

    try:
        return ObjectId(id_val)
    except (InvalidId, TypeError, ValueError):
        raise HTTPException(
            status_code=status_code,
            detail=error_detail or f"Invalid {field_name} format",
        )

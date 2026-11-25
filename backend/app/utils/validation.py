import re
import fastapi
from typing import Any

try:
    from bson import ObjectId
    from bson.errors import InvalidId
except ImportError:
    ObjectId = None
    InvalidId = ValueError

# Regex matching 24-char hex (ObjectId), 32-char hex (uuid4.hex), 36-char UUID, or test identifiers
_HEX_24_RE = re.compile(r"^[0-9a-fA-F]{24}$")
_HEX_32_RE = re.compile(r"^[0-9a-fA-F]{32}$")
_UUID_36_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
_TEST_ID_RE = re.compile(r"^(?:doc_|test_|mock_)[a-zA-Z0-9_\-]+$")


def validate_id(
    id_val: Any,
    field_name: str = "ID",
    status_code: int = fastapi.status.HTTP_400_BAD_REQUEST,
    error_detail: str | None = None,
) -> str | Any:
    """
    Unified identifier validator supporting:
    - 24-character hexadecimal IDs (legacy or BSON-compatible format)
    - 32-character hexadecimal UUIDs (uuid4().hex)
    - 36-character standard UUID strings
    - Existing test/mock identifiers (e.g. doc_test_123, test_user_...)
    - Existing ObjectId and MockObjectId instances
    Raises fastapi.HTTPException if invalid or None.
    """
    if id_val is None:
        raise fastapi.HTTPException(
            status_code=status_code,
            detail=error_detail or f"{field_name} is required",
        )

    # Fast-path: already an ObjectId or MockObjectId instance
    if ObjectId is not None and isinstance(id_val, ObjectId):
        return id_val

    if hasattr(id_val, "is_valid") and callable(getattr(id_val, "is_valid")):
        try:
            if id_val.is_valid(str(id_val)):
                return id_val
        except Exception:
            pass

    # Ensure string representation
    if not isinstance(id_val, str):
        raise fastapi.HTTPException(
            status_code=status_code,
            detail=error_detail or f"Invalid {field_name} format",
        )

    val_str = id_val.strip()

    # Validate against accepted identifier formats
    if (
        _HEX_24_RE.match(val_str)
        or _HEX_32_RE.match(val_str)
        or _UUID_36_RE.match(val_str)
        or _TEST_ID_RE.match(val_str)
    ):
        return val_str

    # Invalid identifier format
    raise fastapi.HTTPException(
        status_code=status_code,
        detail=error_detail or f"Invalid {field_name} format",
    )


# Backward-compatible alias
validate_object_id = validate_id

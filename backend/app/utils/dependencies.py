"""Utility functions for FastAPI authentication.
This module provides ``get_current_user`` that integrates with FastAPI's
dependency injection system via ``fastapi.Depends``. The implementation works
both with the real FastAPI package (production) and with the mock FastAPI
module used in the test suite (see ``backend/tests/mock_env.py``).
"""


import fastapi
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import select

from app.utils.security import decode_token, get_token_jti
from app.database.sqlite import session_scope
from app.database.models import User, RevokedToken
from app.utils.validation import validate_id, validate_object_id

# Security scheme for bearer token validation (used via FastAPI Depends).
security_scheme = HTTPBearer(auto_error=False)

async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = fastapi.Depends(security_scheme),
) -> dict:
    """Return the authenticated user dict or raise an appropriate HTTP error.

    When called from a FastAPI route, ``credentials`` is provided by the
    ``HTTPBearer`` dependency. In unit tests, a mock credentials object is
    passed directly, bypassing the ``Depends`` mechanism.
    """
    # Missing credentials or empty token
    if credentials is None or not getattr(credentials, "credentials", None):
        raise fastapi.HTTPException(
            status_code=fastapi.status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Invalid authentication scheme
    if getattr(credentials, "scheme", "").lower() != "bearer":
        raise fastapi.HTTPException(
            status_code=fastapi.status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication scheme",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    payload = decode_token(token)
    token_jti = get_token_jti(token, payload)
    user_id = payload.get("sub")

    user_id_val = validate_id(
        user_id,
        field_name="user ID",
        status_code=fastapi.status.HTTP_401_UNAUTHORIZED,
        error_detail="Invalid token payload",
    )

    async with session_scope() as session:
        revoked_res = await session.execute(
            select(RevokedToken.jti).where(RevokedToken.jti == token_jti)
        )
        if revoked_res.scalars().first() is not None:
            raise fastapi.HTTPException(
                status_code=fastapi.status.HTTP_401_UNAUTHORIZED,
                detail="Token has been revoked",
                headers={"WWW-Authenticate": "Bearer"},
            )

        result = await session.execute(select(User).where(User.id == str(user_id_val)))
        user_obj = result.scalars().first()

        if not user_obj:
            raise fastapi.HTTPException(
                status_code=fastapi.status.HTTP_401_UNAUTHORIZED,
                detail="User not found",
                headers={"WWW-Authenticate": "Bearer"},
            )

        user_dict = user_obj.to_dict()

    return user_dict

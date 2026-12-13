from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import delete
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from app.config.settings import settings
from app.database.models import RevokedToken
from app.database.sqlite import session_scope
from app.schemas.auth import (
    RegisterRequest,
    LoginRequest,
    ChangePasswordRequest,
    UpdateProfileRequest,
    UserSettingsResponse,
    UserSettingsUpdateRequest,
)
from app.services.auth_service import (
    register_user, login_user, get_profile,
    update_profile, change_password, delete_account,
    get_or_create_user_settings, update_user_settings
)
from app.utils.dependencies import get_current_user, security_scheme
from app.utils.security import decode_token, get_token_jti

router = APIRouter(prefix="/api/auth", tags=["auth"])

@router.post("/register")
async def register(data: RegisterRequest):
    return await register_user(data)

@router.post("/login")
async def login(data: LoginRequest):
    return await login_user(data)

@router.get("/me")
async def me(user: dict = Depends(get_current_user)):
    return await get_profile(user)

@router.post("/logout")
async def logout(credentials: HTTPAuthorizationCredentials | None = Depends(security_scheme)):
    if credentials and getattr(credentials, "scheme", "").lower() == "bearer" and credentials.credentials:
        token = credentials.credentials
        try:
            payload = decode_token(token)
        except HTTPException:
            return {"message": "Logged out"}

        token_jti = get_token_jti(token, payload)
        exp_ts = payload.get("exp")
        if isinstance(exp_ts, (int, float)):
            expires_at = datetime.fromtimestamp(exp_ts, tz=timezone.utc)
        else:
            expires_at = datetime.now(timezone.utc) + timedelta(hours=settings.JWT_EXPIRATION_HOURS)

        now = datetime.now(timezone.utc)
        async with session_scope() as session:
            await session.execute(delete(RevokedToken).where(RevokedToken.expires_at < now))
            stmt = sqlite_insert(RevokedToken).values(
                jti=token_jti,
                expires_at=expires_at,
                revoked_at=now,
            ).on_conflict_do_nothing(index_elements=["jti"])
            await session.execute(stmt)

    return {"message": "Logged out"}

@router.put("/profile")
async def update_user_profile(data: UpdateProfileRequest, user: dict = Depends(get_current_user)):
    return await update_profile(user, data)

@router.put("/change-password")
async def change_user_password(data: ChangePasswordRequest, user: dict = Depends(get_current_user)):
    return await change_password(user, data)

@router.delete("/account")
async def delete_user_account(user: dict = Depends(get_current_user)):
    return await delete_account(user)

@router.get("/settings", response_model=UserSettingsResponse)
async def get_settings(user: dict = Depends(get_current_user)):
    user_id = str(user.get("id") or user.get("_id"))
    return await get_or_create_user_settings(user_id)

@router.put("/settings", response_model=UserSettingsResponse)
async def update_settings(data: UserSettingsUpdateRequest, user: dict = Depends(get_current_user)):
    user_id = str(user.get("id") or user.get("_id"))
    return await update_user_settings(user_id, data)

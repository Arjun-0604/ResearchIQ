from fastapi import APIRouter, Depends
from app.schemas.auth import RegisterRequest, LoginRequest, ChangePasswordRequest, UpdateProfileRequest
from app.services.auth_service import (
    register_user, login_user, get_profile,
    update_profile, change_password, delete_account
)
from app.utils.dependencies import get_current_user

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
async def logout():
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

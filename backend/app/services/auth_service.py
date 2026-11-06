import os
from datetime import datetime, timezone
from fastapi import HTTPException, status
from sqlalchemy import select

from app.schemas.auth import RegisterRequest, LoginRequest, ChangePasswordRequest, UpdateProfileRequest
from app.database.sqlite import session_scope
from app.database.models import User, Document
from app.utils.security import hash_password, verify_password, create_token
from app.models.user import user_response
from app.config.settings import settings
from app.utils.validation import validate_id, validate_object_id
from app.ai import retriever


async def register_user(data: RegisterRequest) -> dict:
    normalized_email = data.email.strip().lower()
    async with session_scope() as session:
        result = await session.execute(select(User).where(User.email == normalized_email))
        existing_user = result.scalars().first()
        if existing_user:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

        user = User(
            name=data.name.strip(),
            email=normalized_email,
            password_hash=hash_password(data.password),
            created_at=datetime.now(timezone.utc),
        )
        session.add(user)
        await session.flush()
        return user_response(user.to_dict())


async def login_user(data: LoginRequest) -> dict:
    normalized_email = data.email.strip().lower()
    async with session_scope() as session:
        result = await session.execute(select(User).where(User.email == normalized_email))
        user = result.scalars().first()

        if not user or not verify_password(data.password, user.password_hash):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

        user_dict = user.to_dict()

    access_token = create_token({"sub": str(user_dict["id"])})
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user_response(user_dict)
    }


async def get_profile(user: dict) -> dict:
    return user_response(user)


async def update_profile(user: dict, data: UpdateProfileRequest) -> dict:
    user_id = validate_id(user.get("id") or user.get("_id"), "user ID")
    if data.name is not None:
        async with session_scope() as session:
            result = await session.execute(select(User).where(User.id == user_id))
            user_obj = result.scalars().first()
            if not user_obj:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
            user_obj.name = data.name.strip()
            user["name"] = user_obj.name
    return user_response(user)


async def change_password(user: dict, data: ChangePasswordRequest) -> dict:
    user_id = validate_id(user.get("id") or user.get("_id"), "user ID")
    async with session_scope() as session:
        result = await session.execute(select(User).where(User.id == user_id))
        user_doc = result.scalars().first()
        if not user_doc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

        if not verify_password(data.current_password, user_doc.password_hash):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Incorrect current password")

        user_doc.password_hash = hash_password(data.new_password)
    return {"message": "Password updated successfully"}


async def delete_account(user: dict) -> dict:
    user_id = validate_id(user.get("id") or user.get("_id"), "user ID")
    user_id_str = str(user_id)

    async with session_scope() as session:
        # 1. Clean up stored document files from disk
        result = await session.execute(select(Document).where(Document.user_id == user_id_str))
        user_docs = result.scalars().all()
        for doc in user_docs:
            filename = doc.filename
            if filename:
                file_path = os.path.join(settings.UPLOAD_DIRECTORY, filename)
                if os.path.exists(file_path):
                    try:
                        os.remove(file_path)
                    except OSError:
                        pass

        # 2. Delete ChromaDB vector collection and all indexed embeddings for the user
        retriever.delete_user_collection(user_id_str)

        # 3. Delete user record (cascading deletes handle documents, conversations, messages, research_tasks)
        result = await session.execute(select(User).where(User.id == user_id_str))
        user_obj = result.scalars().first()
        if user_obj:
            await session.delete(user_obj)

    return {"message": "Account deleted successfully"}

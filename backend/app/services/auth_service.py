import os
import logging
from datetime import datetime, timezone
from fastapi import HTTPException, status
from sqlalchemy import select

from app.schemas.auth import (
    RegisterRequest,
    LoginRequest,
    ChangePasswordRequest,
    UpdateProfileRequest,
    UserSettingsResponse,
    UserSettingsUpdateRequest,
)
from app.database.sqlite import session_scope
from app.database.models import User, Document, UserSettings
from app.utils.security import hash_password, verify_password, create_token
from app.models.user import user_response
from app.config.settings import settings
from app.utils.validation import validate_id, validate_object_id
from app.ai import retriever
from app.services.document_service import get_verified_document_path

logger = logging.getLogger(__name__)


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

        # Atomically create default settings for new user in the same transaction
        from app.schemas.auth import ALLOWED_MODELS
        initial_model = settings.LLM_MODEL if settings.LLM_MODEL in ALLOWED_MODELS else "openai/gpt-4o-mini"
        user_settings = UserSettings(
            user_id=user.id,
            default_model=initial_model,
            default_temperature=0.2,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        session.add(user_settings)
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
        # 1. Clean up stored document files from disk safely
        result = await session.execute(select(Document).where(Document.user_id == user_id_str))
        user_docs = result.scalars().all()
        for doc in user_docs:
            filename = doc.filename
            if filename:
                file_path_obj = get_verified_document_path(filename)
                if file_path_obj and file_path_obj.is_file():
                    try:
                        os.remove(str(file_path_obj))
                        logger.info(f"Deleted document file {file_path_obj} for user {user_id_str}")
                    except OSError as e:
                        logger.error(f"Failed to delete document file {file_path_obj} for user {user_id_str}: {e}")
                else:
                    logger.warning(
                        f"File {filename} for user {user_id_str} not verified or missing on disk during account deletion"
                    )

        # 2. Delete ChromaDB vector collection and all indexed embeddings for the user
        retriever.delete_user_collection(user_id_str)

        # 3. Delete user record (cascading deletes handle documents, conversations, messages, research_tasks)
        result = await session.execute(select(User).where(User.id == user_id_str))
        user_obj = result.scalars().first()
        if user_obj:
            await session.delete(user_obj)

    return {"message": "Account deleted successfully"}


async def get_or_create_user_settings(user_id: str) -> dict:
    clean_user_id = str(validate_id(user_id, "user ID"))
    async with session_scope() as session:
        # 1. Fast read path
        result = await session.execute(select(UserSettings).where(UserSettings.user_id == clean_user_id))
        settings_row = result.scalars().first()
        if settings_row:
            return settings_row.to_dict()

        # 2. Savepoint-isolated creation path for legacy users
        from sqlalchemy.exc import IntegrityError
        from app.schemas.auth import ALLOWED_MODELS
        initial_model = settings.LLM_MODEL if settings.LLM_MODEL in ALLOWED_MODELS else "openai/gpt-4o-mini"
        try:
            async with session.begin_nested():
                new_settings = UserSettings(
                    user_id=clean_user_id,
                    default_model=initial_model,
                    default_temperature=0.2,
                    created_at=datetime.now(timezone.utc),
                    updated_at=datetime.now(timezone.utc),
                )
                session.add(new_settings)
                await session.flush()
                return new_settings.to_dict()
        except IntegrityError:
            # Savepoint rolled back cleanly; concurrent transaction won the race
            result = await session.execute(select(UserSettings).where(UserSettings.user_id == clean_user_id))
            winner = result.scalars().first()
            if winner:
                return winner.to_dict()
            return {
                "id": "",
                "user_id": clean_user_id,
                "default_model": initial_model,
                "default_temperature": 0.2,
                "created_at": None,
                "updated_at": None,
            }


async def update_user_settings(user_id: str, data: UserSettingsUpdateRequest) -> dict:
    clean_user_id = str(validate_id(user_id, "user ID"))
    from app.schemas.auth import ALLOWED_MODELS
    initial_model = settings.LLM_MODEL if settings.LLM_MODEL in ALLOWED_MODELS else "openai/gpt-4o-mini"
    async with session_scope() as session:
        result = await session.execute(select(UserSettings).where(UserSettings.user_id == clean_user_id))
        settings_row = result.scalars().first()
        now = datetime.now(timezone.utc)
        if not settings_row:
            settings_row = UserSettings(
                user_id=clean_user_id,
                default_model=data.default_model or initial_model,
                default_temperature=data.default_temperature if data.default_temperature is not None else 0.2,
                created_at=now,
                updated_at=now,
            )
            session.add(settings_row)
        else:
            if data.default_model is not None:
                settings_row.default_model = data.default_model
            if data.default_temperature is not None:
                settings_row.default_temperature = data.default_temperature
            settings_row.updated_at = now
        await session.flush()
        return settings_row.to_dict()


async def get_user_llm_preferences(user_id: str) -> dict:
    try:
        settings_dict = await get_or_create_user_settings(user_id)
        if settings_dict:
            return {
                "model": settings_dict["default_model"],
                "temperature": float(settings_dict["default_temperature"]),
            }
    except Exception as exc:
        logger.warning(f"Failed to lookup LLM preferences for user {user_id}: {exc}")

    from app.schemas.auth import ALLOWED_MODELS
    initial_model = settings.LLM_MODEL if settings.LLM_MODEL in ALLOWED_MODELS else "openai/gpt-4o-mini"
    return {
        "model": initial_model,
        "temperature": 0.2,
    }

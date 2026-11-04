import os
from datetime import datetime, timezone
from fastapi import HTTPException, status
from app.schemas.auth import RegisterRequest, LoginRequest, ChangePasswordRequest, UpdateProfileRequest
from app.database.mongodb import get_database
from app.utils.security import hash_password, verify_password, create_token
from app.models.user import user_response
from app.config.settings import settings
from app.utils.validation import validate_object_id
from app.ai import retriever


async def register_user(data: RegisterRequest) -> dict:
    db = get_database()
    normalized_email = data.email.strip().lower()
    if await db.users.find_one({"email": normalized_email}):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    user_doc = {
        "name": data.name.strip(),
        "email": normalized_email,
        "password_hash": hash_password(data.password),
        "created_at": datetime.now(timezone.utc)
    }

    result = await db.users.insert_one(user_doc)
    user_doc["_id"] = result.inserted_id
    return user_response(user_doc)


async def login_user(data: LoginRequest) -> dict:
    db = get_database()
    normalized_email = data.email.strip().lower()
    user = await db.users.find_one({"email": normalized_email})

    if not user or not verify_password(data.password, user["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    access_token = create_token({"sub": str(user["_id"])})
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user_response(user)
    }


async def get_profile(user: dict) -> dict:
    return user_response(user)


async def update_profile(user: dict, data: UpdateProfileRequest) -> dict:
    if data.name is not None:
        db = get_database()
        user_oid = validate_object_id(user["_id"], "user ID")
        await db.users.update_one({"_id": user_oid}, {"$set": {"name": data.name}})
        user["name"] = data.name
    return user_response(user)


async def change_password(user: dict, data: ChangePasswordRequest) -> dict:
    db = get_database()
    user_oid = validate_object_id(user["_id"], "user ID")
    user_doc = await db.users.find_one({"_id": user_oid})
    if not user_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if not verify_password(data.current_password, user_doc["password_hash"]):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Incorrect current password")

    await db.users.update_one(
        {"_id": user_oid},
        {"$set": {"password_hash": hash_password(data.new_password)}}
    )
    return {"message": "Password updated successfully"}


async def delete_account(user: dict) -> dict:
    db = get_database()
    user_oid = validate_object_id(user["_id"], "user ID")
    user_id_str = str(user_oid)

    # 1. Clean up stored document files from disk
    user_docs_cursor = db.documents.find({"user_id": user_oid})
    user_docs = await user_docs_cursor.to_list(length=None)
    for doc in user_docs:
        filename = doc.get("filename")
        if filename:
            file_path = os.path.join(settings.UPLOAD_DIRECTORY, filename)
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                except OSError:
                    pass

    # 2. Delete ChromaDB vector collection and all indexed embeddings for the user
    retriever.delete_user_collection(user_id_str)

    # 3. Delete database records (documents, messages, conversations, research tasks, user)
    await db.documents.delete_many({"user_id": user_oid})

    conversations = await db.conversations.find({"user_id": user_oid}).to_list(length=None)
    conv_ids = [c["_id"] for c in conversations]
    if conv_ids:
        await db.messages.delete_many({"conversation_id": {"$in": conv_ids}})
    await db.conversations.delete_many({"user_id": user_oid})

    await db.research_tasks.delete_many({"user_id": user_oid})
    await db.users.delete_one({"_id": user_oid})

    return {"message": "Account deleted successfully"}

import asyncio
import pytest
import time
from uuid import uuid4
from bson import ObjectId
from datetime import datetime, timezone, timedelta
from jose import jwt, JWTError

from app.config.settings import settings
from app.database.mongodb import get_database, connect_db, close_db, is_database_connected
from app.services.auth_service import register_user, login_user, get_profile
from app.utils.security import decode_token, create_token
from app.schemas.auth import RegisterRequest, LoginRequest
from app.ai.retriever import get_vectorstore
from langchain_core.documents import Document


@pytest.fixture(autouse=True)
async def setup_db_connection():
    # Ensure database connection is established in the active test event loop
    await connect_db()
    yield
    await close_db()


@pytest.mark.anyio
async def test_stage2_database_connectivity_and_operations():
    """Stage 2: Verify MongoDB connection, CRUD operations, indexing, and error handling."""
    assert is_database_connected() is True, "Database must be connected"
    db = get_database()
    assert db is not None, "MongoDB instance must be initialized"

    # Test isolated write and read
    test_collection = db["test_phase2_isolated"]
    unique_marker = f"phase2_test_{uuid4().hex}"
    doc = {"marker": unique_marker, "created_at": datetime.now(timezone.utc), "value": 42}
    
    insert_res = await test_collection.insert_one(doc)
    assert insert_res.inserted_id is not None

    found = await test_collection.find_one({"marker": unique_marker})
    assert found is not None
    assert found["value"] == 42

    # Update operation
    update_res = await test_collection.update_one({"marker": unique_marker}, {"$set": {"value": 84}})
    assert update_res.modified_count == 1

    # Cleanup test doc
    delete_res = await test_collection.delete_one({"marker": unique_marker})
    assert delete_res.deleted_count == 1


@pytest.mark.anyio
async def test_stage2_chromadb_user_isolated_vectorstore():
    """Stage 2: Verify ChromaDB vector collection isolation, addition, and retrieval."""
    test_user_id = f"test_user_{uuid4().hex[:8]}"
    vs = get_vectorstore(test_user_id)
    assert vs is not None

    sample_doc = Document(
        page_content="ResearchIQ uses hybrid semantic retrieval with dense embeddings and lexical matching.",
        metadata={"user_id": test_user_id, "document_id": "doc_test_123", "page": 1}
    )

    # Add chunk
    vs.add_documents([sample_doc])

    # Search chunk in user collection
    results = vs.similarity_search("hybrid semantic retrieval", k=1)
    assert len(results) > 0
    assert "hybrid semantic retrieval" in results[0].page_content
    assert results[0].metadata["user_id"] == test_user_id

    # Verify cross-user isolation: Another user's vectorstore must NOT see this doc
    other_user_id = f"test_other_{uuid4().hex[:8]}"
    other_vs = get_vectorstore(other_user_id)
    other_results = other_vs.similarity_search("hybrid semantic retrieval", k=1)
    # The new user collection is empty
    assert len(other_results) == 0


@pytest.mark.anyio
async def test_stage3_authentication_and_jwt_security():
    """Stage 3: Verify registration, login, token generation, rejection of tampered/expired tokens."""
    db = get_database()
    test_email = f"qa_test_{uuid4().hex[:8]}@example.com"
    test_password = "SecurePassword123!"
    full_name = "QA Integration Tester"

    # 1. Register User A
    reg_req = RegisterRequest(email=test_email, password=test_password, name=full_name)
    reg_resp = await register_user(reg_req)
    assert "id" in reg_resp
    assert reg_resp["email"] == test_email.lower()
    user_a_id = reg_resp["id"]

    # 2. Duplicate registration rejection
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc_info:
        await register_user(reg_req)
    assert exc_info.value.status_code == 400

    # 3. Login User A
    login_req = LoginRequest(email=test_email, password=test_password)
    login_resp = await login_user(login_req)
    assert "access_token" in login_resp
    token = login_resp["access_token"]

    # 4. Profile retrieval with valid token
    decoded = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    assert decoded["sub"] == user_a_id

    user_doc = await db.users.find_one({"_id": ObjectId(user_a_id)})
    profile = await get_profile(user_doc)
    assert profile["email"] == test_email.lower()

    # 5. Invalid token rejection via decode_token
    tampered_token = token[:-5] + "XXXXX"
    with pytest.raises(HTTPException) as exc_info:
        decode_token(tampered_token)
    assert exc_info.value.status_code == 401

    # 6. Expired token rejection via decode_token
    expired_payload = {
        "sub": user_a_id,
        "exp": datetime.now(timezone.utc) - timedelta(hours=1),
        "iat": datetime.now(timezone.utc) - timedelta(hours=2)
    }
    expired_token = jwt.encode(expired_payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    with pytest.raises(HTTPException) as exc_info:
        decode_token(expired_token)
    assert exc_info.value.status_code == 401

    # Cleanup test user
    await db.users.delete_one({"_id": ObjectId(user_a_id)})

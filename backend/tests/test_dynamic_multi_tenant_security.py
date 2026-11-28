import os
import shutil
import tempfile
import asyncio
import pytest
from datetime import datetime, timezone, timedelta
from uuid import uuid4
from unittest.mock import patch, MagicMock
from httpx import AsyncClient, ASGITransport
from jose import jwt

from app.main import app
from app.config.settings import settings
from app.database.sqlite import init_db, close_db, reset_engine_loop, session_scope
from app.database.models import User, Document, Conversation, Message, ResearchTask, UserSettings
from app.utils.security import create_token, hash_password
from app.middleware.security import reset_rate_limits
from app.ai.retriever import get_vectorstore, add_documents, search
from langchain_core.documents import Document as LCDocument


@pytest.fixture(scope="module")
def isolated_security_env():
    """Sets up completely isolated temp storage directories for SQLite, ChromaDB, and Uploads."""
    temp_dir = tempfile.mkdtemp(prefix="researchiq_security_test_")
    db_path = os.path.join(temp_dir, "test_security.db").replace("\\", "/")
    chroma_path = os.path.join(temp_dir, "chroma_db").replace("\\", "/")
    upload_path = os.path.join(temp_dir, "uploads").replace("\\", "/")
    os.makedirs(chroma_path, exist_ok=True)
    os.makedirs(upload_path, exist_ok=True)

    orig_db_url = settings.DATABASE_URL
    orig_chroma = settings.CHROMA_PERSIST_DIRECTORY
    orig_upload = settings.UPLOAD_DIRECTORY

    settings.DATABASE_URL = f"sqlite+aiosqlite:///{db_path}"
    settings.CHROMA_PERSIST_DIRECTORY = chroma_path
    settings.UPLOAD_DIRECTORY = upload_path

    reset_engine_loop()
    asyncio.run(init_db(force_reconnect=True))

    yield {
        "temp_dir": temp_dir,
        "db_path": db_path,
        "chroma_path": chroma_path,
        "upload_path": upload_path,
    }

    asyncio.run(close_db())
    reset_engine_loop()
    settings.DATABASE_URL = orig_db_url
    settings.CHROMA_PERSIST_DIRECTORY = orig_chroma
    settings.UPLOAD_DIRECTORY = orig_upload
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture(autouse=True)
def clean_rate_limits():
    reset_rate_limits()
    yield
    reset_rate_limits()


@pytest.mark.anyio
async def test_auth_registration_and_login_lifecycle(isolated_security_env):
    """A. Verify User A and User B registration, login, and rejection of bad credentials."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        # Register User A
        email_a = f"usera_{uuid4().hex[:8]}@example.com"
        reg_a = await client.post("/api/auth/register", json={
            "name": "User Alpha",
            "email": email_a,
            "password": "Password123!"
        })
        assert reg_a.status_code == 200, reg_a.text
        data_a = reg_a.json()
        assert "id" in data_a
        assert data_a["email"] == email_a

        # Register User B
        email_b = f"userb_{uuid4().hex[:8]}@example.com"
        reg_b = await client.post("/api/auth/register", json={
            "name": "User Beta",
            "email": email_b,
            "password": "Password123!"
        })
        assert reg_b.status_code == 200
        data_b = reg_b.json()
        assert "id" in data_b
        assert data_b["email"] == email_b

        # Duplicate registration rejected
        dup_reg = await client.post("/api/auth/register", json={
            "name": "Duplicate User",
            "email": email_a,
            "password": "Password123!"
        })
        assert dup_reg.status_code == 400
        assert "already registered" in dup_reg.json()["detail"].lower()

        # Login User A
        login_a = await client.post("/api/auth/login", json={
            "email": email_a,
            "password": "Password123!"
        })
        assert login_a.status_code == 200
        assert "access_token" in login_a.json()

        # Login with invalid password rejected
        bad_login = await client.post("/api/auth/login", json={
            "email": email_a,
            "password": "WrongPassword999!"
        })
        assert bad_login.status_code == 401
        assert "invalid" in bad_login.json()["detail"].lower()

        # Login with nonexistent email rejected
        bad_email = await client.post("/api/auth/login", json={
            "email": "nonexistent_email_12345@example.com",
            "password": "Password123!"
        })
        assert bad_email.status_code == 401


@pytest.mark.anyio
async def test_auth_jwt_validation_and_token_tampering(isolated_security_env):
    """A. Verify JWT security controls: alg none, expired tokens, tampered signatures, missing auth."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        # 1. Missing Authorization header on protected route
        no_auth = await client.get("/api/auth/me")
        assert no_auth.status_code == 401

        # 2. Alg: none token attack
        alg_none_token = "eyJhbGciOiJub25lIiwidHlwIjoiSldUIn0.eyJzdWIiOiJzb21lX3VzZXIifQ."
        alg_res = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {alg_none_token}"})
        assert alg_res.status_code == 401

        # 3. Expired token
        expired_payload = {
            "sub": "user_expired_test",
            "exp": datetime.now(timezone.utc) - timedelta(hours=2)
        }
        expired_token = jwt.encode(expired_payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
        exp_res = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
        assert exp_res.status_code == 401

        # 4. Tampered signature
        valid_token = create_token({"sub": "valid_user_sub"})
        tampered_token = valid_token[:-4] + "XXXX"
        tamp_res = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {tampered_token}"})
        assert tamp_res.status_code == 401


@pytest.mark.anyio
async def test_auth_password_72_byte_limit_enforced(isolated_security_env):
    """A. Verify 72-byte UTF-8 password limit enforced at registration and change-password."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        # 73-character ASCII string (73 bytes)
        over_limit_pwd = "A" * 73
        res = await client.post("/api/auth/register", json={
            "name": "Overlimit User",
            "email": f"overlimit_{uuid4().hex[:8]}@example.com",
            "password": over_limit_pwd
        })
        assert res.status_code == 422
        assert "72 bytes" in res.text

        # Multi-byte UTF-8 string exceeding 72 bytes (e.g. 25 3-byte characters = 75 bytes)
        utf8_over_limit = "€" * 25  # 25 * 3 = 75 bytes
        res2 = await client.post("/api/auth/register", json={
            "name": "UTF8 User",
            "email": f"utf8_{uuid4().hex[:8]}@example.com",
            "password": utf8_over_limit
        })
        assert res2.status_code == 422
        assert "72 bytes" in res2.text

        # Exactly 72 bytes should pass validation
        exact_72 = "A" * 72
        email_exact = f"exact72_{uuid4().hex[:8]}@example.com"
        res3 = await client.post("/api/auth/register", json={
            "name": "Exact 72 User",
            "email": email_exact,
            "password": exact_72
        })
        assert res3.status_code == 200

        # Login with the exact 72-byte password works
        login_exact = await client.post("/api/auth/login", json={
            "email": email_exact,
            "password": exact_72
        })
        assert login_exact.status_code == 200


@pytest.mark.anyio
async def test_relational_database_tenant_isolation(isolated_security_env):
    """B. Verify relational database tenant isolation across all endpoints (IDOR testing)."""
    user_a_id = uuid4().hex
    user_b_id = uuid4().hex
    token_a = create_token({"sub": user_a_id, "email": "a@example.com"})
    token_b = create_token({"sub": user_b_id, "email": "b@example.com"})
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    doc_a_id = uuid4().hex
    conv_a_id = uuid4().hex
    task_a_id = uuid4().hex

    # Insert User A and User B resources directly in isolated DB
    async with session_scope() as session:
        session.add(User(id=user_a_id, name="User A", email="a@example.com", password_hash="h1"))
        session.add(User(id=user_b_id, name="User B", email="b@example.com", password_hash="h2"))
        session.add(UserSettings(user_id=user_a_id, default_model="openai/gpt-4o-mini", default_temperature=0.2))
        session.add(UserSettings(user_id=user_b_id, default_model="meta-llama/llama-3.3-70b-instruct", default_temperature=0.7))

        session.add(Document(
            id=doc_a_id,
            user_id=user_a_id,
            filename=f"store_{doc_a_id}.pdf",
            original_filename="secret_a.pdf",
            file_size=1024,
            status="completed"
        ))
        session.add(Conversation(
            id=conv_a_id,
            user_id=user_a_id,
            title="User A Secret Chat"
        ))
        session.add(ResearchTask(
            id=task_a_id,
            user_id=user_a_id,
            question="User A Secret Research?",
            status="completed",
            final_answer="Classified Answer A"
        ))

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        # 1. Document access: User B cannot GET User A's document metadata
        res = await client.get(f"/api/documents/{doc_a_id}", headers=headers_b)
        assert res.status_code in [403, 404], f"Expected 403 or 404, got {res.status_code}"

        # 2. Document deletion: User B cannot DELETE User A's document
        res = await client.delete(f"/api/documents/{doc_a_id}", headers=headers_b)
        assert res.status_code in [403, 404]

        # 3. Document file download: User B cannot GET User A's file
        res = await client.get(f"/api/documents/{doc_a_id}/file", headers=headers_b)
        assert res.status_code in [403, 404]

        # 4. Document summarization: User B cannot trigger summarization on User A's document
        res = await client.post(f"/api/documents/{doc_a_id}/summarize", headers=headers_b)
        assert res.status_code in [403, 404]

        # 5. Conversation access: User B cannot GET User A's conversation
        res = await client.get(f"/api/chat/conversations/{conv_a_id}", headers=headers_b)
        assert res.status_code in [403, 404]

        # 6. Conversation update: User B cannot PUT User A's conversation
        res = await client.put(f"/api/chat/conversations/{conv_a_id}", json={"title": "Hacked"}, headers=headers_b)
        assert res.status_code in [403, 404]

        # 7. Conversation deletion: User B cannot DELETE User A's conversation
        res = await client.delete(f"/api/chat/conversations/{conv_a_id}", headers=headers_b)
        assert res.status_code in [403, 404]

        # 8. Research task access: User B cannot GET User A's research task
        res = await client.get(f"/api/research/{task_a_id}", headers=headers_b)
        assert res.status_code in [403, 404]

        # 9. Research cancellation: User B cannot cancel User A's task
        res = await client.post(f"/api/research/{task_a_id}/cancel", headers=headers_b)
        assert res.status_code in [403, 404]

        # 10. Research export: User B cannot export User A's report
        res = await client.get(f"/api/research/{task_a_id}/export?format=markdown", headers=headers_b)
        assert res.status_code in [403, 404]

        # 11. User settings isolation: User B's settings are independent of User A's
        res_a = await client.get("/api/auth/settings", headers=headers_a)
        assert res_a.status_code == 200
        assert res_a.json()["default_model"] == "openai/gpt-4o-mini"
        assert res_a.json()["default_temperature"] == 0.2

        res_b = await client.get("/api/auth/settings", headers=headers_b)
        assert res_b.status_code == 200
        assert res_b.json()["default_model"] == "meta-llama/llama-3.3-70b-instruct"
        assert res_b.json()["default_temperature"] == 0.7


@pytest.mark.anyio
async def test_chromadb_tenant_isolation(isolated_security_env):
    """C. Verify ChromaDB per-user collection isolation and cross-user query prevention."""
    user_a = f"sec_user_a_{uuid4().hex[:6]}"
    user_b = f"sec_user_b_{uuid4().hex[:6]}"

    # Verify collection names are strictly user-derived
    vs_a = get_vectorstore(user_a)
    vs_b = get_vectorstore(user_b)
    assert vs_a._collection.name == f"user_{user_a}"
    assert vs_b._collection.name == f"user_{user_b}"
    assert vs_a._collection.name != vs_b._collection.name

    # Add confidential chunk for User A
    doc_a = LCDocument(
        page_content="Confidential financial report for User Alpha. Revenue was 50 million.",
        metadata={"document_id": "doc_alpha_1", "user_id": user_a, "page": 1, "chunk_index": 0}
    )
    add_documents(user_a, [doc_a], "doc_alpha_1")

    # Add different chunk for User B
    doc_b = LCDocument(
        page_content="Public climate science document for User Beta. Global temperatures rose.",
        metadata={"document_id": "doc_beta_2", "user_id": user_b, "page": 1, "chunk_index": 0}
    )
    add_documents(user_b, [doc_b], "doc_beta_2")

    # Query User A with term from User A document
    results_a = search(user_a, "financial revenue 50 million", k=3)
    assert len(results_a) > 0
    assert any("financial report" in r.page_content.lower() for r in results_a)
    assert all(r.metadata.get("user_id") == user_a for r in results_a)

    # Query User B with EXACT SAME query about User A's revenue:
    # User B MUST NOT retrieve User A's chunks
    results_b = search(user_b, "financial revenue 50 million", k=3)
    assert len(results_b) == 0 or all("financial report" not in r.page_content.lower() for r in results_b)
    assert all(r.metadata.get("user_id") == user_b for r in results_b)

    # User B attempts to query using User A's document_id in filter
    results_b_filtered = search(user_b, "revenue", k=3, document_ids=["doc_alpha_1"])
    assert len(results_b_filtered) == 0


@pytest.mark.anyio
async def test_filesystem_isolation_and_path_traversal(isolated_security_env):
    """D. Verify filesystem containment and path traversal protections."""
    user_id = uuid4().hex
    async with session_scope() as session:
        session.add(User(id=user_id, name="FS User", email=f"fs_{user_id[:8]}@example.com", password_hash="h"))
    token = create_token({"sub": user_id})
    headers = {"Authorization": f"Bearer {token}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        # Traversal attempts in document IDs
        traversals = [
            "../../etc/passwd",
            "..%2f..%2fetc%2fpasswd",
            "..\\..\\windows\\system32\\cmd.exe",
            "/etc/shadow",
            "C:\\Windows\\win.ini",
            "..%5c..%5cboot.ini"
        ]
        for t in traversals:
            res = await client.get(f"/api/documents/{t}", headers=headers)
            assert res.status_code in [400, 404, 422], f"Path traversal '{t}' returned unsafe status {res.status_code}"

            res_file = await client.get(f"/api/documents/{t}/file", headers=headers)
            assert res_file.status_code in [400, 404, 422], f"File traversal '{t}' returned unsafe status {res_file.status_code}"


@pytest.mark.anyio
async def test_upload_and_processing_security(isolated_security_env):
    """F. Verify upload validations: file type, magic bytes, empty files."""
    user_id = uuid4().hex
    async with session_scope() as session:
        session.add(User(id=user_id, name="Upload User", email=f"up_{user_id[:8]}@example.com", password_hash="h"))
    token = create_token({"sub": user_id})
    headers = {"Authorization": f"Bearer {token}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        # Non-PDF extension
        res_ext = await client.post(
            "/api/documents/upload",
            files={"file": ("malicious.exe", b"MZ\x90\x00\x03\x00", "application/octet-stream")},
            headers=headers
        )
        assert res_ext.status_code == 400
        assert "pdf" in res_ext.text.lower()

        # PDF extension but invalid magic bytes (HTML disguised as PDF)
        res_magic = await client.post(
            "/api/documents/upload",
            files={"file": ("fake.pdf", b"<html><body>Not a PDF</body></html>", "application/pdf")},
            headers=headers
        )
        assert res_magic.status_code == 400
        assert "header signature" in res_magic.text.lower()

        # Empty file
        res_empty = await client.post(
            "/api/documents/upload",
            files={"file": ("empty.pdf", b"", "application/pdf")},
            headers=headers
        )
        assert res_empty.status_code == 400
        assert "empty" in res_empty.text.lower()

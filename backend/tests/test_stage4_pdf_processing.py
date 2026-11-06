import os
import pytest
import asyncio
from uuid import uuid4
from fastapi import UploadFile, HTTPException
from sqlalchemy import select

from app.database.sqlite import init_db, session_scope
from app.database.models import User, Document as DBMDocument
from app.services import document_service
from app.ai import retriever


FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "fixtures", "pdfs")


async def _create_test_user(user_id: str | None = None, email: str | None = None) -> dict:
    uid = user_id or uuid4().hex
    uemail = email or f"user_{uid[:8]}@example.com"
    async with session_scope() as session:
        user = User(
            id=uid,
            name="Test User",
            email=uemail,
            password_hash="testpasshash"
        )
        session.add(user)
    return {"_id": uid, "id": uid, "email": uemail}


@pytest.mark.anyio
async def test_stage4_normal_text_pdf_processing():
    """Verify upload, text extraction, chunking, embedding, and vector storage for standard PDF."""
    await init_db(force_reconnect=True)
    user = await _create_test_user(email=f"test_pdf_{uuid4().hex[:6]}@example.com")
    user_id = user["id"]

    pdf_path = os.path.join(FIXTURES_DIR, "sample_research.pdf")
    assert os.path.exists(pdf_path), "sample_research.pdf must exist"

    with open(pdf_path, "rb") as f:
        file_bytes = f.read()

    upload_file = UploadFile(
        filename="sample_research.pdf",
        file=None
    )
    # Mock read() to return file_bytes
    upload_file.read = lambda: asyncio.sleep(0, result=file_bytes)

    # 1. Upload document
    resp = await document_service.upload_document(upload_file, user)
    assert resp["status"] == "uploading"
    assert resp["original_filename"] == "sample_research.pdf"
    doc_id = resp["id"]

    # 2. Wait for background processing to complete
    max_wait = 35
    start_time = asyncio.get_event_loop().time()
    processed_doc = None
    while asyncio.get_event_loop().time() - start_time < max_wait:
        async with session_scope() as session:
            res = await session.execute(select(DBMDocument).where(DBMDocument.id == doc_id))
            d = res.scalars().first()
            if d:
                processed_doc = d.to_dict()
                if processed_doc.get("status") in ("ready", "failed"):
                    break
        await asyncio.sleep(0.5)

    assert processed_doc is not None
    assert processed_doc["status"] == "ready", f"Document processing failed: {processed_doc.get('error_message')}"
    assert processed_doc["page_count"] >= 1

    # 3. Verify chunks stored in ChromaDB
    chunks = retriever.search(user_id=user_id, query="ResearchIQ", k=3, document_ids=[doc_id])
    assert len(chunks) > 0
    assert "ResearchIQ" in chunks[0].page_content
    assert chunks[0].metadata["document_id"] == doc_id
    assert chunks[0].metadata["page"] >= 1

    # Cleanup
    await document_service.delete_document(doc_id, user_id)


@pytest.mark.anyio
async def test_stage4_multipage_pdf_page_number_tracking():
    """Verify page number tracking across multiple pages (1-based indexing)."""
    await init_db(force_reconnect=True)
    user = await _create_test_user()
    user_id = user["id"]

    pdf_path = os.path.join(FIXTURES_DIR, "multipage_report.pdf")
    with open(pdf_path, "rb") as f:
        file_bytes = f.read()

    upload_file = UploadFile(filename="multipage_report.pdf", file=None)
    upload_file.read = lambda: asyncio.sleep(0, result=file_bytes)

    resp = await document_service.upload_document(upload_file, user)
    doc_id = resp["id"]

    # Wait for completion
    doc = None
    for _ in range(30):
        async with session_scope() as session:
            res = await session.execute(select(DBMDocument).where(DBMDocument.id == doc_id))
            d = res.scalars().first()
            if d:
                doc = d.to_dict()
                if doc.get("status") in ("ready", "failed"):
                    break
        await asyncio.sleep(0.5)

    assert doc is not None
    assert doc["status"] == "ready"
    assert doc["page_count"] == 3

    # Search for content specifically on Page 2 and Page 3
    p2_chunks = retriever.search(user_id=user_id, query="HMAC-SHA256 expiration", k=2, document_ids=[doc_id])
    assert len(p2_chunks) > 0
    assert p2_chunks[0].metadata["page"] == 2

    p3_chunks = retriever.search(user_id=user_id, query="Evaluation Metrics recall", k=2, document_ids=[doc_id])
    assert len(p3_chunks) > 0
    assert p3_chunks[0].metadata["page"] == 3

    # Cleanup
    await document_service.delete_document(doc_id, user_id)


@pytest.mark.anyio
async def test_stage4_tabular_pdf_extraction():
    """Verify extraction of structured tabular content."""
    await init_db(force_reconnect=True)
    user = await _create_test_user()
    user_id = user["id"]

    pdf_path = os.path.join(FIXTURES_DIR, "table_benchmark.pdf")
    with open(pdf_path, "rb") as f:
        file_bytes = f.read()

    upload_file = UploadFile(filename="table_benchmark.pdf", file=None)
    upload_file.read = lambda: asyncio.sleep(0, result=file_bytes)

    resp = await document_service.upload_document(upload_file, user)
    doc_id = resp["id"]

    doc = None
    for _ in range(30):
        async with session_scope() as session:
            res = await session.execute(select(DBMDocument).where(DBMDocument.id == doc_id))
            d = res.scalars().first()
            if d:
                doc = d.to_dict()
                if doc.get("status") in ("ready", "failed"):
                    break
        await asyncio.sleep(0.5)

    assert doc is not None
    assert doc["status"] == "ready"
    table_chunks = retriever.search(user_id=user_id, query="Dense-Only Retriever Latency", k=2, document_ids=[doc_id])
    assert len(table_chunks) > 0
    assert "Dense-Only" in table_chunks[0].page_content

    # Cleanup
    await document_service.delete_document(doc_id, user_id)


@pytest.mark.anyio
async def test_stage4_invalid_and_corrupted_pdf_handling():
    """Verify graceful error handling on corrupt PDFs and non-PDF file extension."""
    await init_db(force_reconnect=True)
    user = await _create_test_user()

    # 1. Non-PDF extension rejection
    bad_ext_file = UploadFile(filename="test.txt", file=None)
    with pytest.raises(HTTPException) as exc:
        await document_service.upload_document(bad_ext_file, user)
    assert exc.value.status_code == 400

    # 2. Corrupted PDF processing failure
    pdf_path = os.path.join(FIXTURES_DIR, "corrupted.pdf")
    with open(pdf_path, "rb") as f:
        file_bytes = f.read()

    upload_file = UploadFile(filename="corrupted.pdf", file=None)
    upload_file.read = lambda: asyncio.sleep(0, result=file_bytes)

    resp = await document_service.upload_document(upload_file, user)
    doc_id = resp["id"]

    doc = None
    for _ in range(30):
        async with session_scope() as session:
            res = await session.execute(select(DBMDocument).where(DBMDocument.id == doc_id))
            d = res.scalars().first()
            if d:
                doc = d.to_dict()
                if doc.get("status") in ("ready", "failed"):
                    break
        await asyncio.sleep(0.5)

    # Corrupt PDF must transition to failed status with an error message
    assert doc is not None
    assert doc["status"] == "failed"
    assert "error_message" in doc

    # Cleanup
    await document_service.delete_document(doc_id, user["_id"])


@pytest.mark.anyio
async def test_stage4_cross_user_document_access_isolation():
    """Verify that User B cannot read or delete User A's document."""
    await init_db(force_reconnect=True)
    user_a = await _create_test_user()
    user_b = await _create_test_user()

    pdf_path = os.path.join(FIXTURES_DIR, "sample_research.pdf")
    with open(pdf_path, "rb") as f:
        file_bytes = f.read()

    upload_file = UploadFile(filename="sample_research.pdf", file=None)
    upload_file.read = lambda: asyncio.sleep(0, result=file_bytes)

    # Uploaded by User A
    resp = await document_service.upload_document(upload_file, user_a)
    doc_id = resp["id"]

    # User A can get document
    doc_a = await document_service.get_document(doc_id, user_a["_id"])
    assert doc_a["id"] == doc_id

    # User B attempting to read User A's document gets 403 Forbidden
    with pytest.raises(HTTPException) as exc_read:
        await document_service.get_document(doc_id, user_b["_id"])
    assert exc_read.value.status_code == 403

    # User B attempting to delete User A's document gets 403 Forbidden
    with pytest.raises(HTTPException) as exc_del:
        await document_service.delete_document(doc_id, user_b["_id"])
    assert exc_del.value.status_code == 403

    # Clean up by User A
    await document_service.delete_document(doc_id, user_a["_id"])

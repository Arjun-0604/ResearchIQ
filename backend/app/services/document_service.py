import os
import asyncio
from uuid import uuid4
from datetime import datetime, timezone
from fastapi import UploadFile, HTTPException, status
from bson import ObjectId
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config.settings import settings
from app.database.mongodb import get_database
from app.models.document import document_response
from app.ai import retriever
from app.utils.validation import validate_object_id


async def upload_document(file: UploadFile, user: dict) -> dict:
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    content = await file.read()
    if len(content) > settings.MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="File too large")

    unique_filename = f"{uuid4().hex}_{file.filename}"
    os.makedirs(settings.UPLOAD_DIRECTORY, exist_ok=True)
    file_path = os.path.join(settings.UPLOAD_DIRECTORY, unique_filename)

    with open(file_path, "wb") as f:
        f.write(content)

    db = get_database()
    now = datetime.now(timezone.utc)
    user_oid = validate_object_id(user["_id"], "user ID")

    doc = {
        "user_id": user_oid,
        "filename": unique_filename,
        "original_filename": file.filename,
        "file_size": len(content),
        "status": "uploading",
        "created_at": now,
        "updated_at": now
    }

    result = await db.documents.insert_one(doc)
    doc["_id"] = result.inserted_id

    asyncio.create_task(process_document(str(result.inserted_id), file_path, str(user_oid)))

    return document_response(doc)


async def process_document(document_id: str, file_path: str, user_id: str):
    db = get_database()
    try:
        doc_oid = validate_object_id(document_id, "document ID", status.HTTP_400_BAD_REQUEST)
        await db.documents.update_one({"_id": doc_oid}, {"$set": {"status": "processing", "updated_at": datetime.now(timezone.utc)}})

        loop = asyncio.get_event_loop()
        pages = await loop.run_in_executor(None, lambda: PyPDFLoader(file_path).load())

        await db.documents.update_one({"_id": doc_oid}, {"$set": {"status": "chunking", "updated_at": datetime.now(timezone.utc)}})

        splitter = RecursiveCharacterTextSplitter(chunk_size=settings.CHUNK_SIZE, chunk_overlap=settings.CHUNK_OVERLAP)
        chunks = splitter.split_documents(pages)

        for i, chunk in enumerate(chunks):
            chunk.metadata.update({
                "user_id": user_id,
                "document_id": document_id,
                "page": chunk.metadata.get("page", 0),
                "chunk_index": i
            })

        await db.documents.update_one({"_id": doc_oid}, {"$set": {"status": "embedding", "updated_at": datetime.now(timezone.utc)}})

        retriever.add_documents(user_id, chunks, document_id)

        await db.documents.update_one(
            {"_id": doc_oid},
            {"$set": {"status": "ready", "page_count": len(pages), "updated_at": datetime.now(timezone.utc)}}
        )

    except Exception:
        try:
            if ObjectId.is_valid(document_id):
                await db.documents.update_one({"_id": ObjectId(document_id)}, {"$set": {"status": "failed", "updated_at": datetime.now(timezone.utc)}})
        except Exception:
            pass


async def get_documents(user_id: str) -> list:
    db = get_database()
    user_oid = validate_object_id(user_id, "user ID")
    cursor = db.documents.find({"user_id": user_oid})
    docs = await cursor.to_list(length=None)
    return [document_response(doc) for doc in docs]


async def get_document(document_id: str, user_id: str) -> dict:
    db = get_database()
    doc_oid = validate_object_id(document_id, "document ID", status_code=status.HTTP_404_NOT_FOUND, error_detail="Document not found")
    doc = await db.documents.find_one({"_id": doc_oid})
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if str(doc["user_id"]) != user_id:
        raise HTTPException(status_code=403, detail="Forbidden")
    return document_response(doc)


async def delete_document(document_id: str, user_id: str):
    db = get_database()
    doc_oid = validate_object_id(document_id, "document ID", status_code=status.HTTP_404_NOT_FOUND, error_detail="Document not found")
    doc = await db.documents.find_one({"_id": doc_oid})
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if str(doc["user_id"]) != user_id:
        raise HTTPException(status_code=403, detail="Forbidden")

    file_path = os.path.join(settings.UPLOAD_DIRECTORY, doc["filename"])
    if os.path.exists(file_path):
        try:
            os.remove(file_path)
        except OSError:
            pass

    retriever.delete_document_vectors(user_id, document_id)

    await db.documents.delete_one({"_id": doc_oid})


async def get_document_stats(user_id: str) -> dict:
    db = get_database()
    user_oid = validate_object_id(user_id, "user ID")
    docs = await db.documents.count_documents({"user_id": user_oid})
    convs = await db.conversations.count_documents({"user_id": user_oid})

    conv_cursor = db.conversations.find({"user_id": user_oid}, {"_id": 1})
    conv_ids = [c["_id"] async for c in conv_cursor]
    msgs = await db.messages.count_documents({"conversation_id": {"$in": conv_ids}})

    rtasks = await db.research_tasks.count_documents({"user_id": user_oid})

    return {
        "documents": docs,
        "conversations": convs,
        "messages": msgs,
        "research_tasks": rtasks
    }

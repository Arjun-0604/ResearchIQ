import os
import re
import asyncio
import logging
from pathlib import Path
from uuid import uuid4
from datetime import datetime, timezone
from fastapi import UploadFile, HTTPException, status, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import select, func
from pypdf import PdfReader
from langchain_core.documents import Document as LCDocument
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config.settings import settings
from app.database.sqlite import session_scope
from app.database.models import Document, Conversation, Message, ResearchTask
from app.models.document import document_response
from app.ai import retriever
from app.utils.validation import validate_id, validate_object_id

logger = logging.getLogger(__name__)


def get_verified_document_path(filename: str) -> Path | None:
    """
    Safely locates a stored document on disk with strict containment validation
    and backward-compatible lookup in verified legacy directories.
    Enforces:
      - os.path.basename stripping to eliminate traversal components
      - Symlink and relative path resolution via Path.resolve()
      - Strict directory containment check (relative_to)
      - Returns absolute Path if regular file exists, else None.
    """
    if not filename:
        return None

    safe_basename = os.path.basename(filename.replace("\\", "/"))
    if not safe_basename or safe_basename in (".", ".."):
        return None

    canonical_dir = Path(settings.UPLOAD_DIRECTORY).resolve()

    # Candidate locations in priority order:
    candidate_dirs = [canonical_dir]
    backend_dir = getattr(settings, "BACKEND_DIR", Path(__file__).resolve().parent.parent.parent)
    repo_root = backend_dir.parent
    repo_uploads = (repo_root / "uploads").resolve()
    if repo_uploads != canonical_dir:
        candidate_dirs.append(repo_uploads)
    parent_workspace = repo_root.parent
    parent_uploads = (parent_workspace / "uploads").resolve()
    if parent_uploads != canonical_dir and parent_uploads != repo_uploads:
        candidate_dirs.append(parent_uploads)

    for search_dir in candidate_dirs:
        if not search_dir.is_dir():
            continue
        candidate_path = (search_dir / safe_basename).resolve()
        try:
            # Containment check: candidate must be strictly within search_dir
            candidate_path.relative_to(search_dir)
            if candidate_path.is_file():
                return candidate_path
        except (ValueError, RuntimeError):
            continue

    return None


def _extract_text_with_ocr_fallback(file_path: str) -> tuple[list[LCDocument], bool]:
    """
    Attempts standard PDF text extraction via pypdf.PdfReader first.
    If 0 or insufficient text is found (scanned PDF), attempts OCR fallback if pytesseract is available.
    Returns (pages, is_ocr_used).
    """
    pages = []
    try:
        reader = PdfReader(file_path)
        for idx, page in enumerate(reader.pages):
            text = page.extract_text() or ""
            pages.append(LCDocument(page_content=text, metadata={"page": idx, "source": file_path, "total_pages": len(reader.pages)}))
    except Exception as e:
        logger.warning(f"PdfReader failed on {file_path}: {e}")

    total_text = sum(len(p.page_content.strip()) for p in pages) if pages else 0

    if total_text >= 30:
        return pages, False

    # Scanned PDF detected: attempt OCR
    logger.info(f"Scanned image PDF detected ({total_text} chars). Attempting OCR extraction.")
    try:
        import pytesseract
        from pdf2image import convert_from_path
        images = convert_from_path(file_path)
        ocr_pages = []
        for i, img in enumerate(images):
            ocr_text = pytesseract.image_to_string(img)
            if ocr_text.strip():
                ocr_pages.append(LCDocument(page_content=ocr_text, metadata={"page": i + 1, "source": file_path, "ocr": True}))

        if ocr_pages:
            return ocr_pages, True
    except (ImportError, Exception) as e:
        logger.info(f"OCR fallback unavailable: {e}")

    return pages, False


def _write_file_bytes(file_path: str, content: bytes) -> None:
    with open(file_path, "wb") as f:
        f.write(content)


async def upload_document(file: UploadFile, user: dict) -> dict:
    raw_filename = file.filename or ""
    clean_filename = os.path.basename(raw_filename.replace("\\", "/"))
    if not clean_filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    content = await file.read()
    if not content or len(content) < 4:
        raise HTTPException(status_code=400, detail="Uploaded file is empty or corrupted")

    if not content.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="Invalid PDF format: missing %PDF header signature")

    if len(content) > settings.MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="File too large")

    unique_filename = f"{uuid4().hex}_{clean_filename}"
    canonical_upload_dir = Path(settings.UPLOAD_DIRECTORY).resolve()
    canonical_upload_dir.mkdir(parents=True, exist_ok=True)
    file_path = str((canonical_upload_dir / unique_filename).resolve())

    await asyncio.to_thread(_write_file_bytes, file_path, content)

    user_id_str = str(validate_id(user.get("id") or user.get("_id"), "user ID"))
    now = datetime.now(timezone.utc)

    async with session_scope() as session:
        doc = Document(
            user_id=user_id_str,
            filename=unique_filename,
            original_filename=file.filename,
            file_size=len(content),
            status="uploading",
            created_at=now,
            updated_at=now
        )
        session.add(doc)
        await session.flush()
        doc_dict = doc.to_dict()

    asyncio.create_task(process_document(doc_dict["id"], file_path, user_id_str))

    return document_response(doc_dict)


async def process_document(document_id: str, file_path: str, user_id: str):
    try:
        doc_id_str = str(validate_id(document_id, "document ID", status.HTTP_400_BAD_REQUEST))
        async with session_scope() as session:
            result = await session.execute(select(Document).where(Document.id == doc_id_str))
            doc = result.scalars().first()
            if doc:
                doc.status = "processing"
                doc.updated_at = datetime.now(timezone.utc)

        pages, is_ocr = await asyncio.to_thread(lambda: _extract_text_with_ocr_fallback(file_path))

        total_text_length = sum(len(page.page_content.strip()) for page in pages) if pages else 0
        if total_text_length == 0:
            async with session_scope() as session:
                result = await session.execute(select(Document).where(Document.id == doc_id_str))
                doc = result.scalars().first()
                if doc:
                    doc.status = "failed"
                    doc.error_message = "Document contains no extractable text (e.g., scanned image PDF). Please upload a text-based PDF or install Tesseract OCR on Windows."
                    doc.updated_at = datetime.now(timezone.utc)
            return

        async with session_scope() as session:
            result = await session.execute(select(Document).where(Document.id == doc_id_str))
            doc = result.scalars().first()
            if doc:
                doc.status = "chunking"
                doc.is_ocr = is_ocr
                doc.updated_at = datetime.now(timezone.utc)

        splitter = RecursiveCharacterTextSplitter(chunk_size=settings.CHUNK_SIZE, chunk_overlap=settings.CHUNK_OVERLAP)
        chunks = splitter.split_documents(pages)

        if not chunks:
            async with session_scope() as session:
                result = await session.execute(select(Document).where(Document.id == doc_id_str))
                doc = result.scalars().first()
                if doc:
                    doc.status = "failed"
                    doc.error_message = "Document contains no text chunks to index."
                    doc.updated_at = datetime.now(timezone.utc)
            return

        for i, chunk in enumerate(chunks):
            raw_page = chunk.metadata.get("page", 0)
            # PyPDFLoader uses 0-indexed pages (0 = page 1). Ensure 1-based page numbering for accurate citations.
            page = (raw_page + 1) if (isinstance(raw_page, int) and not is_ocr) else (raw_page if isinstance(raw_page, int) and raw_page > 0 else 1)
            chunk.metadata.update({
                "user_id": user_id,
                "document_id": document_id,
                "page": page,
                "chunk_index": i,
                "ocr": is_ocr
            })

        async with session_scope() as session:
            result = await session.execute(select(Document).where(Document.id == doc_id_str))
            doc = result.scalars().first()
            if doc:
                doc.status = "embedding"
                doc.updated_at = datetime.now(timezone.utc)

        retriever.add_documents(user_id, chunks, document_id)

        async with session_scope() as session:
            result = await session.execute(select(Document).where(Document.id == doc_id_str))
            doc = result.scalars().first()
            if doc:
                doc.status = "ready"
                doc.page_count = len(pages)
                doc.is_ocr = is_ocr
                doc.updated_at = datetime.now(timezone.utc)

    except Exception as exc:
        logger.error(f"process_document error: {exc}")
        try:
            async with session_scope() as session:
                result = await session.execute(select(Document).where(Document.id == document_id))
                doc = result.scalars().first()
                if doc:
                    doc.status = "failed"
                    doc.error_message = str(exc)
                    doc.updated_at = datetime.now(timezone.utc)
        except Exception:
            pass


async def get_documents(user_id: str) -> list:
    user_id_str = str(validate_id(user_id, "user ID"))
    async with session_scope() as session:
        result = await session.execute(select(Document).where(Document.user_id == user_id_str).order_by(Document.created_at.desc()))
        docs = result.scalars().all()
        return [document_response(doc.to_dict()) for doc in docs]


async def get_document(document_id: str, user_id: str) -> dict:
    doc_id_str = str(validate_id(document_id, "document ID", status_code=status.HTTP_404_NOT_FOUND, error_detail="Document not found"))
    async with session_scope() as session:
        result = await session.execute(select(Document).where(Document.id == doc_id_str))
        doc = result.scalars().first()
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")
        if str(doc.user_id) != str(user_id):
            raise HTTPException(status_code=403, detail="Forbidden")
        return document_response(doc.to_dict())


async def delete_document(document_id: str, user_id: str):
    doc_id_str = str(validate_id(document_id, "document ID", status_code=status.HTTP_404_NOT_FOUND, error_detail="Document not found"))
    async with session_scope() as session:
        result = await session.execute(select(Document).where(Document.id == doc_id_str))
        doc = result.scalars().first()
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")
        if str(doc.user_id) != str(user_id):
            raise HTTPException(status_code=403, detail="Forbidden")

        if doc.filename:
            file_path_obj = get_verified_document_path(doc.filename)
            if file_path_obj and file_path_obj.is_file():
                try:
                    os.remove(str(file_path_obj))
                    logger.info(f"Successfully deleted document file: {file_path_obj}")
                except OSError as e:
                    logger.error(f"Failed to delete document file {file_path_obj}: {e}")
            else:
                logger.warning(
                    f"File for document {doc_id_str} ({doc.filename}) not verified or missing on disk during deletion"
                )

        retriever.delete_document_vectors(user_id, doc_id_str)
        await session.delete(doc)


async def get_document_stats(user_id: str) -> dict:
    user_id_str = str(validate_id(user_id, "user ID"))
    async with session_scope() as session:
        docs_count = (await session.execute(select(func.count(Document.id)).where(Document.user_id == user_id_str))).scalar() or 0
        convs_count = (await session.execute(select(func.count(Conversation.id)).where(Conversation.user_id == user_id_str))).scalar() or 0

        msgs_count = (await session.execute(
            select(func.count(Message.id)).join(Conversation, Message.conversation_id == Conversation.id).where(Conversation.user_id == user_id_str)
        )).scalar() or 0

        rtasks_count = (await session.execute(select(func.count(ResearchTask.id)).where(ResearchTask.user_id == user_id_str))).scalar() or 0

        return {
            "documents": docs_count,
            "conversations": convs_count,
            "messages": msgs_count,
            "research_tasks": rtasks_count
        }


def parse_byte_range(range_header: str | None, total_size: int) -> tuple[bool, bool, int, int]:
    """
    Parses a single HTTP Range header string per RFC 7233 / RFC 9110.
    Returns:
        (is_range, is_satisfiable, start_byte, end_byte)
    """
    if not range_header or not isinstance(range_header, str):
        return False, True, 0, max(0, total_size - 1)

    range_header = range_header.strip()
    if not range_header.lower().startswith("bytes="):
        # Unsupported or malformed range unit: ignore per RFC 7233 section 3.1
        return False, True, 0, max(0, total_size - 1)

    spec = range_header[6:].strip()

    # Reject multipart range requests safely by ignoring and serving full content
    if "," in spec:
        return False, True, 0, max(0, total_size - 1)

    match = re.match(r"^(\d*)-(\d*)$", spec)
    if not match:
        # Malformed syntax: ignore Range header per RFC 7233 section 3.1
        return False, True, 0, max(0, total_size - 1)

    start_str, end_str = match.groups()

    # Empty on both sides: "bytes=-"
    if not start_str and not end_str:
        return False, True, 0, max(0, total_size - 1)

    if total_size <= 0:
        return True, False, 0, 0

    if start_str and end_str:
        # Closed range: bytes=start-end
        start = int(start_str)
        end = int(end_str)
        if start > end or start >= total_size:
            return True, False, 0, 0
        end = min(end, total_size - 1)
        return True, True, start, end

    elif start_str:
        # Open-ended range: bytes=start-
        start = int(start_str)
        if start >= total_size:
            return True, False, 0, 0
        return True, True, start, total_size - 1

    else:
        # Suffix range: bytes=-suffix
        suffix = int(end_str)
        if suffix <= 0:
            return True, False, 0, 0
        if suffix >= total_size:
            return True, True, 0, total_size - 1
        return True, True, total_size - suffix, total_size - 1


async def _stream_file_chunked(file_path: str, start: int, length: int, chunk_size: int = 64 * 1024):
    """
    Asynchronously streams `length` bytes from `file_path` starting at `start` offset.
    Reads in bounded chunks (default 64KB) via asyncio.to_thread to avoid blocking the event loop.
    Guarantees the file descriptor is closed in a finally block.
    """
    bytes_remaining = length
    f = await asyncio.to_thread(open, file_path, "rb")
    try:
        if start > 0:
            await asyncio.to_thread(f.seek, start)
        while bytes_remaining > 0:
            read_len = min(chunk_size, bytes_remaining)
            chunk = await asyncio.to_thread(f.read, read_len)
            if not chunk:
                break
            bytes_remaining -= len(chunk)
            yield chunk
    finally:
        await asyncio.to_thread(f.close)


async def stream_document_file(document_id: str, user_id: str, range_header: str | None = None):
    """
    Streams PDF file with HTTP 206 Partial Content (Range) and HTTP 200 support.
    Enforces authentication, ownership authorization, path traversal security,
    and memory-safe chunked streaming.
    """
    # 1. Validate document ID format
    doc_id_str = str(validate_id(
        document_id,
        "document ID",
        status_code=status.HTTP_400_BAD_REQUEST,
        error_detail=f"Invalid document ID format: {document_id}"
    ))

    # 2. Lookup document in database
    async with session_scope() as session:
        result = await session.execute(select(Document).where(Document.id == doc_id_str))
        doc = result.scalars().first()
        if not doc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

        # 3. Ownership / Authorization Check
        if str(doc.user_id) != str(user_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

        filename = doc.filename
        original_filename = doc.original_filename

    # 4. Safe filesystem path resolution & traversal guard
    if not filename:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document file not found on server")

    file_path_obj = get_verified_document_path(filename)
    if file_path_obj is None or not file_path_obj.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document file not found on server")

    file_path = str(file_path_obj)
    total_size = os.path.getsize(file_path)
    safe_disp_filename = re.sub(r'["\r\n]', '', original_filename or "document.pdf") or "document.pdf"

    # 5. Parse and handle byte range
    is_range, is_satisfiable, start, end = parse_byte_range(range_header, total_size)

    if is_range:
        if not is_satisfiable:
            return Response(
                status_code=status.HTTP_416_RANGE_NOT_SATISFIABLE,
                headers={
                    "Content-Range": f"bytes */{total_size}",
                    "Accept-Ranges": "bytes",
                },
                content="Requested range not satisfiable",
                media_type="text/plain",
            )

        content_length = end - start + 1
        headers = {
            "Content-Type": "application/pdf",
            "Content-Disposition": f'inline; filename="{safe_disp_filename}"',
            "Accept-Ranges": "bytes",
            "Content-Range": f"bytes {start}-{end}/{total_size}",
            "Content-Length": str(content_length),
        }
        return StreamingResponse(
            _stream_file_chunked(file_path, start, content_length),
            status_code=status.HTTP_206_PARTIAL_CONTENT,
            headers=headers,
            media_type="application/pdf",
        )

    # Full PDF response (HTTP 200)
    headers = {
        "Content-Type": "application/pdf",
        "Content-Disposition": f'inline; filename="{safe_disp_filename}"',
        "Accept-Ranges": "bytes",
        "Content-Length": str(total_size),
    }
    return StreamingResponse(
        _stream_file_chunked(file_path, 0, total_size),
        status_code=status.HTTP_200_OK,
        headers=headers,
        media_type="application/pdf",
    )

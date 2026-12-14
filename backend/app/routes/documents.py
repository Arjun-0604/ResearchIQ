import logging
from fastapi import APIRouter, Depends, UploadFile, File, Query, HTTPException, Request, status
from sqlalchemy import select

from app.utils.dependencies import get_current_user
from app.services import document_service
from app.services.auth_service import get_user_llm_preferences
from app.schemas.document import CompareRequest, ComparisonResponse
from app.ai import rag_chain
from app.ai.rag_chain import DocumentSummaryError, LLMError
from app.ai.retriever import get_vectorstore
from app.database.sqlite import session_scope
from app.database.models import Document, UsageTelemetry
from app.config.settings import settings
from app.utils.validation import validate_id, validate_object_id

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.post("/upload")
async def upload(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    return await document_service.upload_document(file, user)


@router.get("/")
async def get_all(search: str = Query(None), user: dict = Depends(get_current_user)):
    user_id = str(user.get("id") or user.get("_id"))
    docs = await document_service.get_documents(user_id)
    if search:
        docs = [d for d in docs if search.lower() in (d.get("original_filename") or "").lower()]
    return docs


@router.get("/stats")
async def get_stats(user: dict = Depends(get_current_user)):
    user_id = str(user.get("id") or user.get("_id"))
    return await document_service.get_document_stats(user_id)


@router.get("/{document_id}")
async def get_one(document_id: str, user: dict = Depends(get_current_user)):
    user_id = str(user.get("id") or user.get("_id"))
    return await document_service.get_document(document_id, user_id)


@router.get("/{document_id}/file")
async def get_file(document_id: str, request: Request, user: dict = Depends(get_current_user)):
    user_id = str(user.get("id") or user.get("_id"))
    range_header = request.headers.get("range")
    return await document_service.stream_document_file(
        document_id=document_id,
        user_id=user_id,
        range_header=range_header
    )


@router.delete("/{document_id}")
async def delete(document_id: str, user: dict = Depends(get_current_user)):
    user_id = str(user.get("id") or user.get("_id"))
    await document_service.delete_document(document_id, user_id)
    return {"success": True}


@router.post("/{document_id}/summarize")
async def summarize(document_id: str, user: dict = Depends(get_current_user)):
    user_id = str(user.get("id") or user.get("_id"))
    doc_id_clean = str(validate_id(document_id, "document ID", status_code=404, error_detail="Document not found"))
    await document_service.get_document(doc_id_clean, user_id)
    user_prefs = await get_user_llm_preferences(user_id)
    try:
        summary = await rag_chain.summarize_document(
            user_id,
            doc_id_clean,
            model=user_prefs["model"],
            temperature=user_prefs["temperature"]
        )
    except DocumentSummaryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    except Exception:
        logger.exception("Failed to generate summary for document %s", doc_id_clean)
        raise HTTPException(status_code=500, detail="Failed to generate summary. Please try again later.")

    async with session_scope() as session:
        result = await session.execute(select(Document).where(Document.id == doc_id_clean))
        doc = result.scalars().first()
        if doc:
            doc.summary = summary

        if summary and isinstance(summary, dict) and "telemetry" in summary:
            t_info = summary["telemetry"]
            if isinstance(t_info, dict):
                usage_record = UsageTelemetry(
                    user_id=user_id,
                    task_type="summary",
                    reference_id=doc_id_clean,
                    provider=t_info.get("provider", "openrouter"),
                    model=t_info.get("model", user_prefs["model"]),
                    prompt_tokens=t_info.get("prompt_tokens", 0),
                    completion_tokens=t_info.get("completion_tokens", 0),
                    total_tokens=t_info.get("total_tokens", 0),
                    estimated_cost_usd=t_info.get("estimated_cost_usd", 0.0),
                    usage_source=t_info.get("usage_source", "estimated"),
                )
                session.add(usage_record)

    return summary


@router.post("/compare", response_model=ComparisonResponse)
async def compare(request: CompareRequest, user: dict = Depends(get_current_user)):
    user_id = str(user.get("id") or user.get("_id"))

    # 1. Reject duplicate document selections
    if len(set(request.document_ids)) != len(request.document_ids):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Duplicate document IDs are not permitted for comparison.",
        )

    # 2. Tier 1: Validate ID syntax, existence, and tenant ownership for ALL documents
    loaded_docs = []
    for doc_id in request.document_ids:
        doc_id_clean = str(
            validate_id(doc_id, "document ID", status_code=400, error_detail=f"Invalid document ID format: {doc_id}")
        )
        doc = await document_service.get_document(doc_id_clean, user_id)
        loaded_docs.append((doc_id_clean, doc))

    # 3. Tier 2: Validate ingestion readiness for ALL documents
    for doc_id_clean, doc in loaded_docs:
        doc_status = doc.get("status")
        doc_title = doc.get("original_filename") or doc_id_clean

        if doc_status in ("uploading", "processing", "chunking", "embedding"):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Document '{doc_title}' is still processing ({doc_status}). Please wait until indexing completes before comparing.",
            )
        elif doc_status == "failed":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Document '{doc_title}' failed processing and cannot be compared.",
            )
        elif doc_status != "ready":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Document '{doc_title}' is not ready for comparison (status: {doc_status}).",
            )

    # 4. Tier 3: Validate usable indexed content in vectorstore
    validated_docs = []
    vectorstore = get_vectorstore(user_id)
    collection = vectorstore._collection

    for doc_id_clean, doc in loaded_docs:
        doc_title = doc.get("original_filename") or doc_id_clean
        try:
            chunk_res = collection.get(where={"document_id": doc_id_clean})
            chunks = chunk_res.get("documents", []) if chunk_res else []
        except Exception:
            chunks = []

        if not chunks:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Document '{doc_title}' has no indexed text chunks required for comparison.",
            )

        validated_docs.append({
            "id": doc_id_clean,
            "filename": doc_title,
            "page_count": doc.get("page_count", 0),
            "summary": doc.get("summary"),
        })

    user_prefs = await get_user_llm_preferences(user_id)
    try:
        comparison = await rag_chain.compare_documents(
            user_id,
            request.document_ids,
            model=user_prefs["model"],
            temperature=user_prefs["temperature"],
            doc_metadata=validated_docs,
        )
        if "documents" not in comparison or not comparison["documents"]:
            comparison["documents"] = validated_docs
        return comparison
    except HTTPException:
        raise
    except LLMError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    except Exception:
        logger.exception("Failed to compare documents")
        raise HTTPException(status_code=500, detail="Failed to compare documents. Please try again later.")

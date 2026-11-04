from fastapi import APIRouter, Depends, UploadFile, File, Query, HTTPException
from app.utils.dependencies import get_current_user
from app.services import document_service
from app.schemas.document import CompareRequest
from app.ai import rag_chain
from app.ai.rag_chain import DocumentSummaryError, LLMError
from app.database.mongodb import get_database
from app.utils.validation import validate_object_id

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.post("/upload")
async def upload(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    return await document_service.upload_document(file, user)


@router.get("/")
async def get_all(search: str = Query(None), user: dict = Depends(get_current_user)):
    user_id = str(user["_id"])
    docs = await document_service.get_documents(user_id)
    if search:
        docs = [d for d in docs if search.lower() in (d.get("original_filename") or "").lower()]
    return docs


@router.get("/stats")
async def get_stats(user: dict = Depends(get_current_user)):
    return await document_service.get_document_stats(str(user["_id"]))


@router.get("/{document_id}")
async def get_one(document_id: str, user: dict = Depends(get_current_user)):
    return await document_service.get_document(document_id, str(user["_id"]))


@router.delete("/{document_id}")
async def delete(document_id: str, user: dict = Depends(get_current_user)):
    await document_service.delete_document(document_id, str(user["_id"]))
    return {"success": True}


@router.post("/{document_id}/summarize")
async def summarize(document_id: str, user: dict = Depends(get_current_user)):
    doc_oid = validate_object_id(document_id, "document ID", status_code=404, error_detail="Document not found")
    await document_service.get_document(str(doc_oid), str(user["_id"]))
    try:
        summary = await rag_chain.summarize_document(str(user["_id"]), str(doc_oid))
    except DocumentSummaryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to generate summary: {str(exc)}")

    db = get_database()
    await db.documents.update_one(
        {"_id": doc_oid},
        {"$set": {"summary": summary}}
    )
    return summary


@router.post("/compare")
async def compare(request: CompareRequest, user: dict = Depends(get_current_user)):
    for doc_id in request.document_ids:
        doc_oid = validate_object_id(doc_id, "document ID", status_code=400, error_detail=f"Invalid document ID format: {doc_id}")
        await document_service.get_document(str(doc_oid), str(user["_id"]))
    try:
        comparison = await rag_chain.compare_documents(str(user["_id"]), request.document_ids)
        return comparison
    except LLMError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to compare documents: {str(exc)}")

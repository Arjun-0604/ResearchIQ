import json
import asyncio
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from starlette.responses import StreamingResponse
from app.utils.dependencies import get_current_user
from app.schemas.chat import ChatRequest, RenameConversationRequest
from app.database.mongodb import get_database
from app.models.conversation import conversation_response, message_response
from app.ai import rag_chain
from app.ai.llm import get_llm, handle_llm_exception, LLMError
from app.ai.rag_chain import DocumentSummaryError
from app.ai.prompts import QA_PROMPT
from app.ai.retriever import search, async_search
from app.ai.citation_verifier import verify_answer_citations
from app.utils.validation import validate_object_id
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from bson import ObjectId

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("/")
async def chat(request: ChatRequest, user: dict = Depends(get_current_user)):
    db = get_database()
    user_oid = validate_object_id(user["_id"], "user ID")
    user_id = str(user_oid)
    now = datetime.now(timezone.utc)

    conversation_id = request.conversation_id
    if not conversation_id:
        title = request.message[:50]
        conv = {
            "user_id": user_oid,
            "title": title,
            "created_at": now,
            "updated_at": now
        }
        res = await db.conversations.insert_one(conv)
        conv_oid = res.inserted_id
        conversation_id = str(conv_oid)
    else:
        conv_oid = validate_object_id(conversation_id, "conversation ID", status_code=404, error_detail="Conversation not found")
        conv = await db.conversations.find_one({"_id": conv_oid})
        if not conv or str(conv["user_id"]) != user_id:
            raise HTTPException(status_code=403, detail="Forbidden")

    cursor = db.messages.find({"conversation_id": conv_oid}).sort("created_at", -1).limit(10)
    recent_msgs = await cursor.to_list(length=10)
    recent_msgs.reverse()

    history = [{"role": m["role"], "content": m["content"]} for m in recent_msgs]

    valid_document_ids = []
    if request.document_ids:
        for did in request.document_ids:
            doc_oid = validate_object_id(did, "document ID", status_code=400, error_detail=f"Invalid document ID format: {did}")
            owned_doc = await db.documents.find_one({"_id": doc_oid, "user_id": user_oid})
            if not owned_doc:
                raise HTTPException(status_code=404, detail=f"Document {did} not found")
            valid_document_ids.append(str(doc_oid))

    try:
        answer_data = await rag_chain.ask_question(user_id, request.message, valid_document_ids, history)
    except LLMError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to generate answer: {str(exc)}")

    answer = answer_data.get("answer", "")
    sources = answer_data.get("sources", [])
    verification = answer_data.get("verification", {})

    user_msg = {
        "conversation_id": conv_oid,
        "role": "user",
        "content": request.message,
        "created_at": datetime.now(timezone.utc)
    }
    await db.messages.insert_one(user_msg)

    asst_msg = {
        "conversation_id": conv_oid,
        "role": "assistant",
        "content": answer,
        "sources": sources,
        "verification": verification,
        "created_at": datetime.now(timezone.utc)
    }
    await db.messages.insert_one(asst_msg)

    await db.conversations.update_one(
        {"_id": conv_oid},
        {"$set": {"updated_at": datetime.now(timezone.utc)}}
    )

    return {
        "answer": answer,
        "sources": sources,
        "verification": verification,
        "conversation_id": conversation_id
    }


@router.post("/stream")
async def chat_stream(request: ChatRequest, user: dict = Depends(get_current_user)):
    """
    Server-Sent Events (SSE) streaming endpoint for real-time token delivery and citation verification.
    """
    db = get_database()
    user_oid = validate_object_id(user["_id"], "user ID")
    user_id = str(user_oid)
    now = datetime.now(timezone.utc)

    conversation_id = request.conversation_id
    if not conversation_id:
        title = request.message[:50]
        conv = {
            "user_id": user_oid,
            "title": title,
            "created_at": now,
            "updated_at": now
        }
        res = await db.conversations.insert_one(conv)
        conv_oid = res.inserted_id
        conversation_id = str(conv_oid)
    else:
        conv_oid = validate_object_id(conversation_id, "conversation ID", status_code=404, error_detail="Conversation not found")
        conv = await db.conversations.find_one({"_id": conv_oid})
        if not conv or str(conv["user_id"]) != user_id:
            raise HTTPException(status_code=403, detail="Forbidden")

    cursor = db.messages.find({"conversation_id": conv_oid}).sort("created_at", -1).limit(10)
    recent_msgs = await cursor.to_list(length=10)
    recent_msgs.reverse()

    history = [{"role": m["role"], "content": m["content"]} for m in recent_msgs]

    valid_document_ids = []
    if request.document_ids:
        for did in request.document_ids:
            doc_oid = validate_object_id(did, "document ID", status_code=400, error_detail=f"Invalid document ID format: {did}")
            owned_doc = await db.documents.find_one({"_id": doc_oid, "user_id": user_oid})
            if not owned_doc:
                raise HTTPException(status_code=404, detail=f"Document {did} not found")
            valid_document_ids.append(str(doc_oid))

    # Retrieve chunks
    chunks = await async_search(user_id, request.message, k=5, document_ids=valid_document_ids)
    context_parts = []
    sources = []
    unique_sources = set()
    raw_context_chunks = []

    for chunk in chunks:
        doc_id = chunk.metadata.get("document_id")
        page = chunk.metadata.get("page", 1)
        if isinstance(page, int) and page == 0:
            page = 1
        chunk_idx = chunk.metadata.get("chunk_index", 0)
        relevance_score = chunk.metadata.get("relevance_score", 1.0)

        source_key = f"{doc_id}_{page}"
        filename = "Unknown Document"
        if source_key not in unique_sources:
            unique_sources.add(source_key)
            try:
                query_id = ObjectId(doc_id) if isinstance(doc_id, str) and ObjectId.is_valid(doc_id) else (doc_id if isinstance(doc_id, ObjectId) else None)
                if query_id:
                    doc_record = await db.documents.find_one({"_id": query_id})
                    if doc_record:
                        filename = doc_record.get("original_filename", "Unknown Document")
            except Exception:
                pass

            sources.append({
                "document": filename,
                "page": page,
                "chunk_id": chunk_idx,
                "document_id": str(doc_id),
                "relevance_score": relevance_score
            })

        context_parts.append(f"--- [Doc: {filename} | Page: {page}] ---\n{chunk.page_content}")
        raw_context_chunks.append({
            "document": filename,
            "page": page,
            "chunk_id": chunk_idx,
            "content": chunk.page_content
        })

    context_str = "\n\n".join(context_parts) if context_parts else "No relevant document excerpts were found."
    system_content = QA_PROMPT.format(context=context_str)

    messages = [SystemMessage(content=system_content)]
    for msg in history:
        if msg.get("role") == "user":
            messages.append(HumanMessage(content=msg.get("content", "")))
        elif msg.get("role") == "assistant":
            messages.append(AIMessage(content=msg.get("content", "")))
    messages.append(HumanMessage(content=request.message))

    async def event_generator():
        # Step 1: Send metadata event
        meta_payload = {
            "conversation_id": conversation_id,
            "sources": sources
        }
        yield f"event: metadata\ndata: {json.dumps(meta_payload)}\n\n"

        # Step 2: Stream tokens
        full_answer = []
        try:
            llm = get_llm(temperature=0.2, streaming=True)
            async for token_chunk in llm.astream(messages):
                token_text = token_chunk.content
                if token_text:
                    full_answer.append(token_text)
                    yield f"event: token\ndata: {json.dumps({'content': token_text})}\n\n"
        except Exception as exc:
            err = handle_llm_exception(exc, action_name="streaming question answering")
            yield f"event: error\ndata: {json.dumps({'detail': err.message, 'status_code': err.status_code})}\n\n"
            return

        final_text = "".join(full_answer)

        # Step 3: Run citation verification
        verification_data = verify_answer_citations(
            answer=final_text,
            sources=sources,
            context_chunks=raw_context_chunks
        )
        yield f"event: verification\ndata: {json.dumps(verification_data)}\n\n"

        # Step 4: Persist to DB
        user_msg = {
            "conversation_id": conv_oid,
            "role": "user",
            "content": request.message,
            "created_at": datetime.now(timezone.utc)
        }
        await db.messages.insert_one(user_msg)

        asst_msg = {
            "conversation_id": conv_oid,
            "role": "assistant",
            "content": final_text,
            "sources": sources,
            "verification": verification_data,
            "created_at": datetime.now(timezone.utc)
        }
        await db.messages.insert_one(asst_msg)

        await db.conversations.update_one(
            {"_id": conv_oid},
            {"$set": {"updated_at": datetime.now(timezone.utc)}}
        )

        yield f"event: done\ndata: {json.dumps({'status': 'complete'})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/conversations")
async def get_conversations(user: dict = Depends(get_current_user)):
    db = get_database()
    user_oid = validate_object_id(user["_id"], "user ID")
    cursor = db.conversations.find({"user_id": user_oid}).sort("updated_at", -1)
    convs = await cursor.to_list(length=None)
    return [conversation_response(c) for c in convs]


@router.get("/conversations/{conversation_id}")
async def get_conversation(conversation_id: str, user: dict = Depends(get_current_user)):
    db = get_database()
    user_id = str(user["_id"])
    conv_oid = validate_object_id(conversation_id, "conversation ID", status_code=404, error_detail="Conversation not found")
    conv = await db.conversations.find_one({"_id": conv_oid})
    if not conv or str(conv["user_id"]) != user_id:
        raise HTTPException(status_code=404, detail="Conversation not found")

    cursor = db.messages.find({"conversation_id": conv_oid}).sort("created_at", 1)
    msgs = await cursor.to_list(length=None)

    res = conversation_response(conv)
    res["messages"] = [message_response(m) for m in msgs]
    return res


@router.put("/conversations/{conversation_id}")
async def rename_conversation(conversation_id: str, request: RenameConversationRequest, user: dict = Depends(get_current_user)):
    db = get_database()
    user_id = str(user["_id"])
    conv_oid = validate_object_id(conversation_id, "conversation ID", status_code=404, error_detail="Conversation not found")
    conv = await db.conversations.find_one({"_id": conv_oid})
    if not conv or str(conv["user_id"]) != user_id:
        raise HTTPException(status_code=404, detail="Conversation not found")

    await db.conversations.update_one(
        {"_id": conv_oid},
        {"$set": {"title": request.title, "updated_at": datetime.now(timezone.utc)}}
    )
    return {"success": True}


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(conversation_id: str, user: dict = Depends(get_current_user)):
    db = get_database()
    user_id = str(user["_id"])
    conv_oid = validate_object_id(conversation_id, "conversation ID", status_code=404, error_detail="Conversation not found")
    conv = await db.conversations.find_one({"_id": conv_oid})
    if not conv or str(conv["user_id"]) != user_id:
        raise HTTPException(status_code=404, detail="Conversation not found")

    await db.messages.delete_many({"conversation_id": conv_oid})
    await db.conversations.delete_one({"_id": conv_oid})
    return {"success": True}

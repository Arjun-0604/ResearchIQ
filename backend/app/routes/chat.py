import json
import asyncio
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from starlette.responses import StreamingResponse
from sqlalchemy import select, delete

from app.utils.dependencies import get_current_user
from app.schemas.chat import ChatRequest, RenameConversationRequest
from app.database.sqlite import session_scope
from app.database.models import Conversation, Message, Document, UsageTelemetry
from app.config.settings import settings
from app.models.conversation import conversation_response, message_response
from app.ai import rag_chain
from app.ai.llm import get_llm, handle_llm_exception, LLMError
from app.ai.rag_chain import DocumentSummaryError
from app.ai.prompts import QA_PROMPT
from app.ai.retriever import search, async_search
from app.ai.citation_verifier import verify_answer_citations
from app.services.auth_service import get_user_llm_preferences
from app.utils.validation import validate_id, validate_object_id
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("/")
async def chat(request: ChatRequest, user: dict = Depends(get_current_user)):
    user_id = str(validate_id(user.get("id") or user.get("_id"), "user ID"))
    now = datetime.now(timezone.utc)

    conversation_id = request.conversation_id
    conv_id_str = None

    async with session_scope() as session:
        if not conversation_id:
            title = request.message[:50]
            conv = Conversation(
                user_id=user_id,
                title=title,
                created_at=now,
                updated_at=now
            )
            session.add(conv)
            await session.flush()
            conv_id_str = conv.id
        else:
            conv_id_str = str(validate_id(conversation_id, "conversation ID", status_code=404, error_detail="Conversation not found"))
            result = await session.execute(select(Conversation).where(Conversation.id == conv_id_str))
            conv = result.scalars().first()
            if not conv or str(conv.user_id) != user_id:
                raise HTTPException(status_code=403, detail="Forbidden")

        # Load last 10 messages
        result = await session.execute(
            select(Message).where(Message.conversation_id == conv_id_str).order_by(Message.created_at.desc()).limit(10)
        )
        recent_msgs = list(result.scalars().all())
        recent_msgs.reverse()
        history = [{"role": m.role, "content": m.content} for m in recent_msgs]

        valid_document_ids = []
        if request.document_ids:
            for did in request.document_ids:
                doc_id_clean = str(validate_id(did, "document ID", status_code=400, error_detail=f"Invalid document ID format: {did}"))
                doc_res = await session.execute(select(Document).where(Document.id == doc_id_clean, Document.user_id == user_id))
                owned_doc = doc_res.scalars().first()
                if not owned_doc:
                    raise HTTPException(status_code=404, detail=f"Document {did} not found")
                valid_document_ids.append(doc_id_clean)

    user_prefs = await get_user_llm_preferences(user_id)
    try:
        answer_data = await rag_chain.ask_question(
            user_id,
            request.message,
            valid_document_ids,
            history,
            model=user_prefs["model"],
            temperature=user_prefs["temperature"]
        )
    except LLMError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    except Exception:
        logger.exception("Failed to generate chat answer")
        raise HTTPException(status_code=500, detail="Failed to generate answer. Please try again later.")

    answer = answer_data.get("answer", "")
    sources = answer_data.get("sources", [])
    verification = answer_data.get("verification", {})

    telemetry = answer_data.get("telemetry", {})

    async with session_scope() as session:
        user_msg = Message(
            conversation_id=conv_id_str,
            role="user",
            content=request.message,
            created_at=datetime.now(timezone.utc)
        )
        asst_msg = Message(
            conversation_id=conv_id_str,
            role="assistant",
            content=answer,
            sources=sources,
            verification=verification,
            telemetry=telemetry,
            created_at=datetime.now(timezone.utc)
        )
        session.add(user_msg)
        session.add(asst_msg)
        await session.flush()

        if telemetry and isinstance(telemetry, dict):
            usage_audit = UsageTelemetry(
                user_id=user_id,
                task_type="chat",
                reference_id=asst_msg.id,
                provider=telemetry.get("provider", "openrouter"),
                model=telemetry.get("model", user_prefs["model"]),
                prompt_tokens=telemetry.get("prompt_tokens", 0),
                completion_tokens=telemetry.get("completion_tokens", 0),
                total_tokens=telemetry.get("total_tokens", 0),
                estimated_cost_usd=telemetry.get("estimated_cost_usd", 0.0),
                usage_source=telemetry.get("usage_source", "estimated"),
            )
            session.add(usage_audit)

        result = await session.execute(select(Conversation).where(Conversation.id == conv_id_str))
        conv_obj = result.scalars().first()
        if conv_obj:
            conv_obj.updated_at = datetime.now(timezone.utc)

    return {
        "answer": answer,
        "sources": sources,
        "verification": verification,
        "telemetry": telemetry,
        "conversation_id": conv_id_str
    }


@router.post("/stream")
async def chat_stream(request: ChatRequest, user: dict = Depends(get_current_user)):
    """
    Server-Sent Events (SSE) streaming endpoint for real-time token delivery and citation verification.
    """
    user_id = str(validate_id(user.get("id") or user.get("_id"), "user ID"))
    now = datetime.now(timezone.utc)

    conversation_id = request.conversation_id
    conv_id_str = None

    async with session_scope() as session:
        if not conversation_id:
            title = request.message[:50]
            conv = Conversation(
                user_id=user_id,
                title=title,
                created_at=now,
                updated_at=now
            )
            session.add(conv)
            await session.flush()
            conv_id_str = conv.id
        else:
            conv_id_str = str(validate_id(conversation_id, "conversation ID", status_code=404, error_detail="Conversation not found"))
            result = await session.execute(select(Conversation).where(Conversation.id == conv_id_str))
            conv = result.scalars().first()
            if not conv or str(conv.user_id) != user_id:
                raise HTTPException(status_code=403, detail="Forbidden")

        # Load last 10 messages
        result = await session.execute(
            select(Message).where(Message.conversation_id == conv_id_str).order_by(Message.created_at.desc()).limit(10)
        )
        recent_msgs = list(result.scalars().all())
        recent_msgs.reverse()
        history = [{"role": m.role, "content": m.content} for m in recent_msgs]

        valid_document_ids = []
        if request.document_ids:
            for did in request.document_ids:
                doc_id_clean = str(validate_id(did, "document ID", status_code=400, error_detail=f"Invalid document ID format: {did}"))
                doc_res = await session.execute(select(Document).where(Document.id == doc_id_clean, Document.user_id == user_id))
                owned_doc = doc_res.scalars().first()
                if not owned_doc:
                    raise HTTPException(status_code=404, detail=f"Document {did} not found")
                valid_document_ids.append(doc_id_clean)

    # Retrieve chunks
    chunks = await async_search(user_id, request.message, k=5, document_ids=valid_document_ids)

    # Phase 3: Relevance gate - refuse unanswerable / low-relevance queries in stream
    top_score = max((float(c.metadata.get("relevance_score", c.metadata.get("hybrid_score", 0.0))) for c in chunks), default=0.0)
    min_score = getattr(settings, "RETRIEVAL_MIN_SCORE", 0.35)
    if not chunks or top_score < min_score:
        refusal_text = "I couldn't find this in your documents."
        async def refusal_event_generator():
            yield f"data: {json.dumps({'event': 'token', 'token': refusal_text})}\n\n"
            yield f"data: {json.dumps({'event': 'done', 'sources': [], 'verification': {'verified': True, 'refusal': True}})}\n\n"

        async with session_scope() as session:
            user_msg = Message(
                conversation_id=conv_id_str,
                role="user",
                content=request.message,
                created_at=datetime.now(timezone.utc)
            )
            session.add(user_msg)
            assistant_msg = Message(
                conversation_id=conv_id_str,
                role="assistant",
                content=refusal_text,
                sources=[],
                verification={"verified": True, "refusal": True},
                telemetry={"relevance_gate_refusal": True, "top_retrieval_score": round(top_score, 4)},
                created_at=datetime.now(timezone.utc)
            )
            session.add(assistant_msg)
        return StreamingResponse(refusal_event_generator(), media_type="text/event-stream")
    # Upfront load user LLM preferences before returning StreamingResponse
    user_prefs = await get_user_llm_preferences(user_id)
    user_model = user_prefs["model"]
    user_temperature = user_prefs["temperature"]

    context_parts = []
    sources = []
    unique_sources = set()
    raw_context_chunks = []

    # Map doc ids to filenames
    doc_filenames = {}
    async with session_scope() as session:
        for chunk in chunks:
            doc_id = chunk.metadata.get("document_id")
            if doc_id and str(doc_id) not in doc_filenames:
                res = await session.execute(select(Document).where(Document.id == str(doc_id)))
                d = res.scalars().first()
                if d:
                    doc_filenames[str(doc_id)] = d.original_filename

    for chunk in chunks:
        doc_id = chunk.metadata.get("document_id")
        page = chunk.metadata.get("page", 1)
        if isinstance(page, int) and page == 0:
            page = 1
        chunk_idx = chunk.metadata.get("chunk_index", 0)
        relevance_score = chunk.metadata.get("relevance_score", 1.0)

        source_key = f"{doc_id}_{page}"
        filename = doc_filenames.get(str(doc_id), "Unknown Document")
        if source_key not in unique_sources:
            unique_sources.add(source_key)
            sources.append({
                "document": filename,
                "page": page,
                "chunk_id": chunk_idx,
                "document_id": str(doc_id) if doc_id else None,
                "passage_text": chunk.page_content,
                "relevance_score": relevance_score
            })

        context_parts.append(f"--- [Doc: {filename} | Page: {page}] ---\n{chunk.page_content}")
        raw_context_chunks.append({
            "document": filename,
            "page": page,
            "chunk_id": chunk_idx,
            "document_id": str(doc_id) if doc_id else None,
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
            "conversation_id": conv_id_str,
            "sources": sources
        }
        yield f"event: metadata\ndata: {json.dumps(meta_payload)}\n\n"

        # Step 2: Stream tokens
        full_answer = []
        token_usage_accumulated = None
        try:
            llm = get_llm(model=user_model, temperature=user_temperature, streaming=True)
            async for token_chunk in llm.astream(messages):
                token_text = token_chunk.content
                if token_text:
                    full_answer.append(token_text)
                    yield f"event: token\ndata: {json.dumps({'content': token_text})}\n\n"
                if hasattr(token_chunk, "usage_metadata") and token_chunk.usage_metadata:
                    token_usage_accumulated = token_chunk.usage_metadata
                elif hasattr(token_chunk, "response_metadata") and token_chunk.response_metadata:
                    meta = token_chunk.response_metadata
                    if "token_usage" in meta or "usage" in meta:
                        token_usage_accumulated = meta.get("token_usage") or meta.get("usage")
        except Exception as exc:
            err = handle_llm_exception(exc, action_name="streaming question answering")
            yield f"event: error\ndata: {json.dumps({'detail': err.message, 'status_code': err.status_code})}\n\n"
            return

        final_text = "".join(full_answer)

        # Extract/calculate token telemetry for streaming chat (Audit Finding F-02)
        from app.ai.telemetry import TokenTelemetry, calculate_cost_usd, extract_telemetry_from_response
        full_prompt_text = "\n".join([str(m.content) for m in messages])

        telemetry_rec = None
        if token_usage_accumulated and isinstance(token_usage_accumulated, dict):
            prompt_tok = token_usage_accumulated.get("input_tokens") or token_usage_accumulated.get("prompt_tokens", 0)
            comp_tok = token_usage_accumulated.get("output_tokens") or token_usage_accumulated.get("completion_tokens", 0)
            tot_tok = token_usage_accumulated.get("total_tokens", prompt_tok + comp_tok)
            if tot_tok > 0:
                cost = calculate_cost_usd(user_model, prompt_tok, comp_tok)
                telemetry_rec = TokenTelemetry(
                    provider="openrouter",
                    model=user_model,
                    prompt_tokens=prompt_tok,
                    completion_tokens=comp_tok,
                    total_tokens=tot_tok,
                    estimated_cost_usd=cost,
                    usage_source="provider_reported"
                )

        if telemetry_rec is None:
            telemetry_rec = extract_telemetry_from_response(
                response=None,
                model=user_model,
                provider="openrouter",
                prompt_text=full_prompt_text,
                completion_text=final_text
            )

        telemetry_dict = telemetry_rec.to_dict()

        # Step 3: Run citation verification
        verification_data = verify_answer_citations(
            answer=final_text,
            sources=sources,
            context_chunks=raw_context_chunks
        )
        yield f"event: verification\ndata: {json.dumps(verification_data)}\n\n"

        # Step 4: Persist to DB
        async with session_scope() as session:
            user_msg = Message(
                conversation_id=conv_id_str,
                role="user",
                content=request.message,
                created_at=datetime.now(timezone.utc)
            )
            asst_msg = Message(
                conversation_id=conv_id_str,
                role="assistant",
                content=final_text,
                sources=sources,
                verification=verification_data,
                telemetry=telemetry_dict,
                created_at=datetime.now(timezone.utc)
            )
            session.add(user_msg)
            session.add(asst_msg)
            await session.flush()

            usage_audit = UsageTelemetry(
                user_id=user_id,
                task_type="chat_stream",
                reference_id=asst_msg.id,
                provider=telemetry_rec.provider,
                model=telemetry_rec.model,
                prompt_tokens=telemetry_rec.prompt_tokens,
                completion_tokens=telemetry_rec.completion_tokens,
                total_tokens=telemetry_rec.total_tokens,
                estimated_cost_usd=telemetry_rec.estimated_cost_usd,
                usage_source=telemetry_rec.usage_source,
            )
            session.add(usage_audit)

            res = await session.execute(select(Conversation).where(Conversation.id == conv_id_str))
            c = res.scalars().first()
            if c:
                c.updated_at = datetime.now(timezone.utc)

        yield f"event: done\ndata: {json.dumps({'status': 'complete', 'telemetry': telemetry_dict})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/conversations")
async def get_conversations(user: dict = Depends(get_current_user)):
    user_id = str(validate_id(user.get("id") or user.get("_id"), "user ID"))
    async with session_scope() as session:
        result = await session.execute(
            select(Conversation).where(Conversation.user_id == user_id).order_by(Conversation.updated_at.desc())
        )
        convs = result.scalars().all()
        return [conversation_response(c.to_dict()) for c in convs]


@router.get("/conversations/{conversation_id}")
async def get_conversation(conversation_id: str, user: dict = Depends(get_current_user)):
    user_id = str(validate_id(user.get("id") or user.get("_id"), "user ID"))
    conv_id_str = str(validate_id(conversation_id, "conversation ID", status_code=404, error_detail="Conversation not found"))
    async with session_scope() as session:
        result = await session.execute(select(Conversation).where(Conversation.id == conv_id_str))
        conv = result.scalars().first()
        if not conv or str(conv.user_id) != user_id:
            raise HTTPException(status_code=404, detail="Conversation not found")

        msg_result = await session.execute(
            select(Message).where(Message.conversation_id == conv_id_str).order_by(Message.created_at.asc())
        )
        msgs = msg_result.scalars().all()

        res = conversation_response(conv.to_dict())
        res["messages"] = [message_response(m.to_dict()) for m in msgs]
        return res


@router.put("/conversations/{conversation_id}")
async def rename_conversation(conversation_id: str, request: RenameConversationRequest, user: dict = Depends(get_current_user)):
    user_id = str(validate_id(user.get("id") or user.get("_id"), "user ID"))
    conv_id_str = str(validate_id(conversation_id, "conversation ID", status_code=404, error_detail="Conversation not found"))
    async with session_scope() as session:
        result = await session.execute(select(Conversation).where(Conversation.id == conv_id_str))
        conv = result.scalars().first()
        if not conv or str(conv.user_id) != user_id:
            raise HTTPException(status_code=404, detail="Conversation not found")

        conv.title = request.title
        conv.updated_at = datetime.now(timezone.utc)
    return {"success": True}


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(conversation_id: str, user: dict = Depends(get_current_user)):
    user_id = str(validate_id(user.get("id") or user.get("_id"), "user ID"))
    conv_id_str = str(validate_id(conversation_id, "conversation ID", status_code=404, error_detail="Conversation not found"))
    async with session_scope() as session:
        result = await session.execute(select(Conversation).where(Conversation.id == conv_id_str))
        conv = result.scalars().first()
        if not conv or str(conv.user_id) != user_id:
            raise HTTPException(status_code=404, detail="Conversation not found")

        await session.delete(conv)
    return {"success": True}

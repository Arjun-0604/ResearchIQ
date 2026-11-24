import json
import random
import logging
from typing import Optional, Any
from sqlalchemy import select
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from app.ai.llm import get_llm, handle_llm_exception, LLMError
from app.ai.retriever import search, async_search, get_vectorstore
from app.ai.prompts import QA_PROMPT, CHUNK_SUMMARY_PROMPT, FINAL_SUMMARY_PROMPT, COMPARISON_PROMPT
from app.ai.citation_verifier import verify_answer_citations
from app.database.sqlite import session_scope
from app.database.models import Document

logger = logging.getLogger(__name__)


class DocumentSummaryError(LLMError):
    """Backwards-compatible exception class for document summarization failures."""
    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message, status_code=status_code)


def handle_rag_llm_exception(exc: Exception, action_name: str = "operation") -> DocumentSummaryError:
    """Wraps handle_llm_exception and returns a DocumentSummaryError for summarization and chat."""
    base_err = handle_llm_exception(exc, action_name=action_name)
    msg = base_err.message
    if "NotFoundError" in exc.__class__.__name__ or base_err.status_code == 404:
        msg = "Configured LLM model not found or unavailable on OpenRouter. Please check LLM_MODEL in your backend .env file."
    return DocumentSummaryError(msg, status_code=base_err.status_code)


async def ask_question(
    user_id: str,
    question: str,
    document_ids: Optional[list[str]] = None,
    conversation_history: Optional[list[dict]] = None
) -> dict[str, Any]:
    """
    RAG-powered question answering with source citations and evidence-based citation verification.
    """
    llm = get_llm(temperature=0.2)
    chunks = await async_search(user_id, question, k=5, document_ids=document_ids)

    # Phase 3: Relevance gate - refuse unanswerable / low-relevance queries
    top_score = max((float(c.metadata.get("relevance_score", c.metadata.get("hybrid_score", 0.0))) for c in chunks), default=0.0)
    min_score = getattr(settings, "RETRIEVAL_MIN_SCORE", 0.35)
    if not chunks or top_score < min_score:
        logger.info(f"Relevance gate triggered (top_score={top_score:.4f} < min_score={min_score:.4f}). Refusing query.")
        return {
            "answer": "I couldn't find this in your documents.",
            "sources": [],
            "verification": {
                "verified": True,
                "verification_score": 1.0,
                "total_claims": 0,
                "supported_claims": 0,
                "partially_supported_claims": 0,
                "unsupported_claims": 0,
                "refusal": True,
                "claims": []
            },
            "telemetry": {
                "total_tokens": 0,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "relevance_gate_refusal": True,
                "top_retrieval_score": round(top_score, 4)
            }
        }

    context_parts = []
    sources = []
    unique_sources = set()
    raw_context_chunks = []

    doc_filenames = {}
    async with session_scope() as session:
        for chunk in chunks:
            doc_id = chunk.metadata.get("document_id")
            if doc_id and str(doc_id) not in doc_filenames:
                try:
                    res = await session.execute(select(Document).where(Document.id == str(doc_id)))
                    d = res.scalars().first()
                    if d:
                        doc_filenames[str(doc_id)] = d.original_filename
                except Exception as e:
                    logger.warning(f"Failed to lookup document filename: {e}")

    for chunk in chunks:
        doc_id = chunk.metadata.get("document_id")
        page = chunk.metadata.get("page", 1)
        if isinstance(page, int) and page == 0:
            page = 1
        chunk_idx = chunk.metadata.get("chunk_index", 0)
        relevance_score = chunk.metadata.get("relevance_score", 1.0)

        source_key = f"{doc_id}_{page}"
        filename = doc_filenames.get(str(doc_id), "Unknown Document") if doc_id else "Unknown Document"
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

    if conversation_history:
        for msg in conversation_history[-10:]:
            if msg.get("role") == "user":
                messages.append(HumanMessage(content=msg.get("content", "")))
            elif msg.get("role") == "assistant":
                messages.append(AIMessage(content=msg.get("content", "")))

    messages.append(HumanMessage(content=question))

    try:
        response = await llm.ainvoke(messages)
        answer_text = response.content
    except Exception as exc:
        raise handle_llm_exception(exc, action_name="question answering") from exc

    # Extract token and cost telemetry (Audit Finding F-02)
    from app.ai.telemetry import extract_telemetry_from_response
    telemetry_record = extract_telemetry_from_response(
        response=response,
        model=settings.LLM_MODEL,
        provider="openrouter",
        prompt_text=system_content + "\n" + question,
        completion_text=answer_text
    )

    # Perform automated claim and citation verification
    verification_data = verify_answer_citations(
        answer=answer_text,
        sources=sources,
        context_chunks=raw_context_chunks
    )

    return {
        "answer": answer_text,
        "sources": sources,
        "verification": verification_data,
        "telemetry": telemetry_record.to_dict()
    }


async def summarize_document(user_id: str, document_id: str) -> dict[str, Any]:
    """
    Hierarchical map-reduce summarization pipeline:
    Distills multi-page PDFs in batches of 5 chunks before generating a publication-quality JSON summary.
    """
    vectorstore = get_vectorstore(user_id)
    collection = vectorstore._collection
    results = collection.get(where={"document_id": document_id})
    chunks = results.get("documents", [])

    if not chunks:
        raise DocumentSummaryError(
            "Document has no indexed text chunks. Please ensure the PDF is indexed or contains extractable text.",
            status_code=400,
        )

    llm = get_llm(temperature=0.2)
    batch_size = 5
    batches = [chunks[i:i + batch_size] for i in range(0, len(chunks), batch_size)]
    batch_summaries = []

    from app.ai.telemetry import extract_telemetry_from_response, TokenTelemetry, calculate_cost_usd
    from app.config.settings import settings

    total_prompt_tokens = 0
    total_completion_tokens = 0
    all_provider_reported = True

    try:
        for batch in batches:
            batch_text = "\n\n".join(batch)
            prompt = CHUNK_SUMMARY_PROMPT.format(text=batch_text)
            res = await llm.ainvoke([HumanMessage(content=prompt)])
            batch_summaries.append(res.content)

            batch_telem = extract_telemetry_from_response(
                response=res,
                model=settings.LLM_MODEL,
                provider="openrouter",
                prompt_text=prompt,
                completion_text=res.content,
            )
            total_prompt_tokens += batch_telem.prompt_tokens
            total_completion_tokens += batch_telem.completion_tokens
            if batch_telem.usage_source != "provider_reported":
                all_provider_reported = False

        combined_summaries = "\n\n".join(batch_summaries)
        final_prompt = FINAL_SUMMARY_PROMPT.format(summaries=combined_summaries)
        final_res = await llm.ainvoke([HumanMessage(content=final_prompt)])

        final_telem = extract_telemetry_from_response(
            response=final_res,
            model=settings.LLM_MODEL,
            provider="openrouter",
            prompt_text=final_prompt,
            completion_text=final_res.content,
        )
        total_prompt_tokens += final_telem.prompt_tokens
        total_completion_tokens += final_telem.completion_tokens
        if final_telem.usage_source != "provider_reported":
            all_provider_reported = False
    except Exception as exc:
        if isinstance(exc, DocumentSummaryError):
            raise
        raise handle_rag_llm_exception(exc, action_name="summarization") from exc

    tot_tokens = total_prompt_tokens + total_completion_tokens
    cost_usd = calculate_cost_usd(settings.LLM_MODEL, total_prompt_tokens, total_completion_tokens)
    telemetry_record = TokenTelemetry(
        provider="openrouter",
        model=settings.LLM_MODEL,
        prompt_tokens=total_prompt_tokens,
        completion_tokens=total_completion_tokens,
        total_tokens=tot_tokens,
        estimated_cost_usd=cost_usd,
        usage_source="provider_reported" if all_provider_reported and tot_tokens > 0 else "estimated",
    )

    try:
        content = final_res.content.strip()
        if content.startswith("```json"):
            content = content[7:-3].strip()
        elif content.startswith("```"):
            content = content[3:-3].strip()
        parsed = json.loads(content)
        if isinstance(parsed, dict) and parsed:
            parsed["telemetry"] = telemetry_record.to_dict()
            return parsed
        raise DocumentSummaryError(
            "LLM returned an invalid summary structure. Please retry.",
            status_code=502,
        )
    except json.JSONDecodeError as exc:
        logger.warning(f"Failed to parse LLM summary JSON: {final_res.content[:200]}")
        raise DocumentSummaryError(
            "Failed to parse summary into valid JSON. Provider returned non-conforming format.",
            status_code=502,
        ) from exc


async def compare_documents(user_id: str, document_ids: list[str]) -> dict[str, Any]:
    """
    Cross-document comparative analysis identifying similarities, differences, and contradictions.
    """
    llm = get_llm(temperature=0.2)
    vectorstore = get_vectorstore(user_id)
    collection = vectorstore._collection

    docs_context_parts = []
    for doc_id in document_ids:
        results = collection.get(where={"document_id": doc_id})
        chunks = results.get("documents", [])
        if chunks:
            sample_size = min(8, len(chunks))
            sampled_chunks = chunks[:3] + random.sample(chunks[3:], max(0, sample_size - 3)) if len(chunks) > 3 else chunks
            docs_context_parts.append(f"=== Document ID: {doc_id} ===\n" + "\n\n".join(sampled_chunks))

    if not docs_context_parts:
        return {
            "overview": "No indexed text found for the selected documents.",
            "similarities": [],
            "differences": [],
            "contradictions_or_conflicts": [],
            "key_takeaways": "Please ensure the selected documents are indexed before comparing."
        }

    documents_context = "\n\n".join(docs_context_parts)
    prompt = COMPARISON_PROMPT.format(documents_context=documents_context)

    try:
        res = await llm.ainvoke([HumanMessage(content=prompt)])
        content = res.content.strip()
        if content.startswith("```json"):
            content = content[7:-3].strip()
        elif content.startswith("```"):
            content = content[3:-3].strip()
        return json.loads(content)
    except Exception as exc:
        raise handle_llm_exception(exc, action_name="document comparison") from exc

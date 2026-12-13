import json
import random
import logging
from typing import Optional, Any
from sqlalchemy import select
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from app.ai.llm import get_llm, handle_llm_exception, LLMError
from app.ai.retriever import search, async_search, get_vectorstore
from app.ai.prompts import QA_PROMPT, CHUNK_SUMMARY_PROMPT, FINAL_SUMMARY_PROMPT, COMPARISON_PROMPT
from app.ai.citation_verifier import verify_answer_citations, verify_comparison_claims
from app.database.sqlite import session_scope
from app.database.models import Document
from app.config.settings import settings

logger = logging.getLogger(__name__)


class DocumentSummaryError(LLMError):
    """Backwards-compatible exception class for document summarization failures."""
    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message, status_code=status_code)


def handle_rag_llm_exception(exc: Exception, action_name: str = "operation", model: Optional[str] = None) -> DocumentSummaryError:
    """Wraps handle_llm_exception and returns a DocumentSummaryError for summarization and chat."""
    base_err = handle_llm_exception(exc, action_name=action_name, model=model)
    return DocumentSummaryError(base_err.message, status_code=base_err.status_code)


async def ask_question(
    user_id: str,
    question: str,
    document_ids: Optional[list[str]] = None,
    conversation_history: Optional[list[dict]] = None,
    model: Optional[str] = None,
    temperature: Optional[float] = None
) -> dict[str, Any]:
    """
    RAG-powered question answering with source citations and evidence-based citation verification.
    """
    active_temp = temperature if temperature is not None else 0.2
    llm = get_llm(model=model, temperature=active_temp)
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
                "verification_score": 100.0,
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
        raise handle_llm_exception(exc, action_name="question answering", model=model) from exc

    # Extract token and cost telemetry (Audit Finding F-02)
    from app.ai.telemetry import extract_telemetry_from_response
    active_model = model or settings.LLM_MODEL
    telemetry_record = extract_telemetry_from_response(
        response=response,
        model=active_model,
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


async def summarize_document(
    user_id: str,
    document_id: str,
    model: Optional[str] = None,
    temperature: Optional[float] = None
) -> dict[str, Any]:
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

    active_temp = temperature if temperature is not None else 0.2
    active_model = model or settings.LLM_MODEL
    llm = get_llm(model=model, temperature=active_temp)
    batch_size = 5
    batches = [chunks[i:i + batch_size] for i in range(0, len(chunks), batch_size)]
    batch_summaries = []

    from app.ai.telemetry import extract_telemetry_from_response, TokenTelemetry, calculate_cost_usd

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
                model=active_model,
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
            model=active_model,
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
        raise handle_rag_llm_exception(exc, action_name="summarization", model=active_model) from exc

    tot_tokens = total_prompt_tokens + total_completion_tokens
    cost_usd = calculate_cost_usd(active_model, total_prompt_tokens, total_completion_tokens)
    telemetry_record = TokenTelemetry(
        provider="openrouter",
        model=active_model,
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


COMPARISON_DIMENSIONAL_QUERIES: list[tuple[str, str]] = [
    ("methodology", "methodology architecture algorithmic framework model approach design pipeline"),
    ("datasets", "datasets experimental setup benchmarks evaluation corpora baselines training data"),
    ("results", "results performance metrics accuracy BLEU F1 throughput latency error rate benchmark evaluation"),
    ("limitations", "limitations constraints trade-offs failure modes drawbacks future work conflicts"),
]


def _calculate_chunk_budget(doc_count: int) -> int:
    if doc_count <= 2:
        return 6
    if doc_count == 3:
        return 5
    return 4


def _format_summary_anchor(summary_obj: Any) -> Optional[str]:
    if not summary_obj:
        return None
    if isinstance(summary_obj, str) and summary_obj.strip():
        return f"[Executive Document Summary]:\n{summary_obj.strip()}"
    if isinstance(summary_obj, dict):
        detailed = summary_obj.get("detailed_summary") if isinstance(summary_obj.get("detailed_summary"), dict) else {}
        parts = []
        if detailed.get("abstract"):
            parts.append(f"- Abstract: {detailed['abstract']}")
        if detailed.get("problem"):
            parts.append(f"- Core Problem: {detailed['problem']}")
        if detailed.get("methodology"):
            parts.append(f"- Methodology: {detailed['methodology']}")
        if detailed.get("key_findings"):
            parts.append(f"- Key Findings: {detailed['key_findings']}")
        if detailed.get("key_facts_and_figures"):
            parts.append(f"- Key Metrics: {detailed['key_facts_and_figures']}")
        if detailed.get("limitations"):
            parts.append(f"- Stated Limitations: {detailed['limitations']}")

        if not parts:
            short = summary_obj.get("short_summary")
            if isinstance(short, list):
                parts = [f"- {s}" for s in short if str(s).strip()]
            elif isinstance(short, str) and short.strip():
                parts = [f"- {short.strip()}"]

        if parts:
            return "[Executive Document Summary]:\n" + "\n".join(parts)
    return None


async def select_comparison_evidence(
    user_id: str,
    doc_id: str,
    doc_label: str,
    summary_obj: Optional[Any] = None,
    budget: int = 5,
    collection: Any = None,
) -> tuple[str, list[dict[str, Any]]]:
    """
    Deterministic evidence selection pipeline for multi-document comparison.
    Tiers:
      1. Summary Anchor: Incorporates pre-computed Document.summary if available.
      2. Dimensional Retrieval: Queries vectorstore across core analytical dimensions.
      3. Deduplication & Deterministic Tie-Breaking: Merges candidates using stable keys.
      4. Fallback: Uses deterministic collection ordering if retrieval yields insufficient chunks.
    Returns:
      (wrapped_doc_context_string, list_of_internal_evidence_dicts)
    """
    from langchain_core.documents import Document as LCDocument

    summary_text = _format_summary_anchor(summary_obj)
    candidates_by_key: dict[str, dict[str, Any]] = {}

    # Tier 2: Multi-faceted dimensional hybrid retrieval
    try:
        for dim_name, dim_query in COMPARISON_DIMENSIONAL_QUERIES:
            dim_chunks = await async_search(
                user_id=user_id,
                query=dim_query,
                k=max(2, budget // 2),
                document_ids=[doc_id]
            )
            for chunk in dim_chunks:
                c_idx = chunk.metadata.get("chunk_index")
                c_id = chunk.metadata.get("chunk_id") or chunk.metadata.get("id")
                c_key = f"{doc_id}_{c_idx}" if c_idx is not None else (str(c_id) if c_id else chunk.page_content.strip()[:100])
                score = float(chunk.metadata.get("relevance_score", chunk.metadata.get("hybrid_score", 0.0)))
                if c_key not in candidates_by_key or score > candidates_by_key[c_key]["score"]:
                    candidates_by_key[c_key] = {
                        "doc": chunk,
                        "score": score,
                        "key": c_key,
                    }
    except Exception as exc:
        logger.debug(f"Dimensional async_search for doc {doc_id} encountered exception: {exc}")

    # Fallback / supplementary chunk loading from vectorstore collection
    if len(candidates_by_key) < budget and collection is not None:
        try:
            raw_res = collection.get(where={"document_id": doc_id})
            raw_docs = raw_res.get("documents", []) if raw_res else []
            raw_metas = raw_res.get("metadatas", []) if raw_res else []
            raw_ids = raw_res.get("ids", []) if raw_res else []

            for idx, text in enumerate(raw_docs):
                meta = raw_metas[idx] if idx < len(raw_metas) and isinstance(raw_metas[idx], dict) else {}
                c_idx = meta.get("chunk_index", idx)
                c_key = f"{doc_id}_{c_idx}"
                if c_key not in candidates_by_key:
                    chunk_doc = LCDocument(
                        page_content=text,
                        metadata={
                            "document_id": doc_id,
                            "page": meta.get("page", 1),
                            "chunk_index": c_idx,
                            "chunk_id": raw_ids[idx] if idx < len(raw_ids) else f"{doc_id}_{c_idx}",
                            **meta,
                        }
                    )
                    candidates_by_key[c_key] = {
                        "doc": chunk_doc,
                        "score": 0.0,
                        "key": c_key,
                    }
        except Exception as exc:
            logger.warning(f"collection.get fallback for doc {doc_id} encountered exception: {exc}")

    if not candidates_by_key:
        return "", []

    # Deterministic sorting & selection: score desc, page asc, chunk_index asc, content asc
    def _sort_key(item):
        d = item["doc"]
        score = item["score"]
        page = int(d.metadata.get("page", 1))
        chunk_idx = int(d.metadata.get("chunk_index", 0))
        content_snippet = d.page_content[:50]
        return (-score, page, chunk_idx, content_snippet)

    sorted_candidates = sorted(candidates_by_key.values(), key=_sort_key)
    selected_items = sorted_candidates[:budget]

    # Document presentation ordering: chronological (page asc, chunk_index asc)
    selected_items.sort(key=lambda it: (
        int(it["doc"].metadata.get("page", 1)),
        int(it["doc"].metadata.get("chunk_index", 0)),
        it["doc"].page_content[:50]
    ))

    internal_items = []
    excerpt_parts = []
    for item in selected_items:
        d = item["doc"]
        page = int(d.metadata.get("page", 1))
        chunk_idx = int(d.metadata.get("chunk_index", 0))
        chunk_id = d.metadata.get("chunk_id") or d.metadata.get("id") or f"{doc_id}_{chunk_idx}"
        content = d.page_content.strip()

        internal_items.append({
            "document_id": doc_id,
            "document_name": doc_label,
            "page": page,
            "chunk_index": chunk_idx,
            "chunk_id": str(chunk_id),
            "content": content,
            "relevance_score": round(item["score"], 4),
            "dense_score": d.metadata.get("dense_score"),
            "lexical_score": d.metadata.get("lexical_score"),
            "reranker_score": d.metadata.get("reranker_score"),
        })
        excerpt_parts.append(f"[Page {page}, Chunk {chunk_idx}]\n{content}")

    doc_body = f"=== Document: {doc_label} (ID: {doc_id}) ===\n"
    if summary_text:
        doc_body += f"{summary_text}\n\n"
    doc_body += "\n\n".join(excerpt_parts)

    wrapped_doc_context = (
        f'<untrusted_document_context document_id="{doc_id}" filename="{doc_label}">\n'
        f"{doc_body}\n"
        f"</untrusted_document_context>"
    )
    return wrapped_doc_context, internal_items


async def compare_documents(
    user_id: str,
    document_ids: list[str],
    model: Optional[str] = None,
    temperature: Optional[float] = None,
    doc_metadata: Optional[list[dict[str, Any]]] = None,
) -> dict[str, Any]:
    """
    Cross-document comparative analysis identifying similarities, differences, and contradictions.
    Uses deterministic evidence selection combining document summaries with dimensional hybrid retrieval.
    """
    active_temp = temperature if temperature is not None else 0.2
    llm = get_llm(model=model, temperature=active_temp)
    vectorstore = get_vectorstore(user_id)
    collection = getattr(vectorstore, "_collection", None)

    id_to_meta = {d["id"]: d for d in (doc_metadata or []) if isinstance(d, dict) and "id" in d}
    id_to_name = {d_id: m.get("filename", d_id) for d_id, m in id_to_meta.items()}
    budget = _calculate_chunk_budget(len(document_ids))

    docs_context_parts = []
    all_evidence_items = []

    for doc_id in document_ids:
        doc_label = id_to_name.get(doc_id, f"Document {doc_id}")
        doc_meta = id_to_meta.get(doc_id, {})
        doc_summary = doc_meta.get("summary")

        wrapped_ctx, evidence_items = await select_comparison_evidence(
            user_id=user_id,
            doc_id=doc_id,
            doc_label=doc_label,
            summary_obj=doc_summary,
            budget=budget,
            collection=collection,
        )
        if wrapped_ctx:
            docs_context_parts.append(wrapped_ctx)
            all_evidence_items.extend(evidence_items)

    if not docs_context_parts:
        return {
            "overview": "No indexed text found for the selected documents.",
            "research_problem": "Unable to extract research problem due to missing indexed text.",
            "methodology_comparison": "Unable to compare methodologies due to missing indexed text.",
            "approach": "Unable to compare approaches due to missing indexed text.",
            "datasets": "Unable to compare datasets due to missing indexed text.",
            "results_comparison": "Unable to compare results due to missing indexed text.",
            "similarities": [],
            "differences": [],
            "contradictions_or_conflicts": [],
            "key_takeaways": "Please ensure the selected documents are indexed before comparing.",
            "documents": doc_metadata or [],
            "structured_similarities": [],
            "structured_differences": [],
            "structured_contradictions": [],
            "claims": [],
            "verification": {
                "total_claims": 0,
                "supported_claims": 0,
                "partially_supported_claims": 0,
                "unsupported_claims": 0,
                "unverified_claims": 0,
                "grounding_score": None,
            },
        }

    documents_context = "\n\n".join(docs_context_parts)
    prompt = COMPARISON_PROMPT.format(documents_context=documents_context)

    try:
        res = await llm.ainvoke([HumanMessage(content=prompt)])
        content = res.content.strip() if hasattr(res, "content") else str(res).strip()
        if content.startswith("```json"):
            content = content[7:-3].strip()
        elif content.startswith("```"):
            content = content[3:-3].strip()
        parsed = json.loads(content)
    except json.JSONDecodeError as exc:
        raw_snippet = getattr(res, "content", str(res))[:200] if "res" in locals() else str(exc)
        logger.warning(f"Failed to parse LLM comparison JSON: {raw_snippet}")
        raise LLMError(
            "Failed to parse document comparison into valid JSON. Provider returned non-conforming format.",
            status_code=502,
            error_code="json_parse_error"
        ) from exc
    except Exception as exc:
        raise handle_llm_exception(exc, action_name="document comparison", model=model) from exc

    if not isinstance(parsed, dict):
        raise LLMError(
            "LLM comparison returned an invalid structure. Expected a JSON object.",
            status_code=502,
            error_code="invalid_response_structure"
        )

    def _clean_str(val: Any) -> str:
        if val is None:
            return ""
        if isinstance(val, list):
            return "\n".join(str(item) for item in val if item)
        return str(val).strip()

    def _clean_list(val: Any) -> list[str]:
        if val is None:
            return []
        if isinstance(val, list):
            return [str(item).strip() for item in val if str(item).strip()]
        if isinstance(val, str) and val.strip():
            return [val.strip()]
        return []

    sim_list = _clean_list(parsed.get("similarities"))
    diff_list = _clean_list(parsed.get("differences"))
    contra_list = _clean_list(parsed.get("contradictions_or_conflicts") or parsed.get("conflicts"))

    all_raw_claims = sim_list + diff_list + contra_list
    structured_sim: list[dict[str, Any]] = []
    structured_diff: list[dict[str, Any]] = []
    structured_contra: list[dict[str, Any]] = []
    verified_claims: list[dict[str, Any]] = []
    verification_summary = {
        "total_claims": 0,
        "supported_claims": 0,
        "partially_supported_claims": 0,
        "unsupported_claims": 0,
        "unverified_claims": 0,
        "grounding_score": None,
    }

    if all_raw_claims:
        try:
            verified_claims = verify_comparison_claims(
                claims=all_raw_claims,
                evidence_items=all_evidence_items,
                compared_doc_ids=document_ids,
            )
            n_sim = len(sim_list)
            n_diff = len(diff_list)
            structured_sim = verified_claims[:n_sim]
            structured_diff = verified_claims[n_sim:n_sim + n_diff]
            structured_contra = verified_claims[n_sim + n_diff:]

            total_c = len(verified_claims)
            sup_c = sum(1 for c in verified_claims if c.get("verification_status") == "supported")
            part_c = sum(1 for c in verified_claims if c.get("verification_status") == "partially_supported")
            unsup_c = sum(1 for c in verified_claims if c.get("verification_status") == "unsupported")
            unver_c = sum(1 for c in verified_claims if c.get("verification_status") in ("unverified", "verification_failed"))

            evaluated_c = sup_c + part_c + unsup_c
            if evaluated_c == 0:
                g_score = None
            else:
                g_score = round(((sup_c + 0.5 * part_c) / evaluated_c) * 100.0, 1)

            verification_summary = {
                "total_claims": total_c,
                "supported_claims": sup_c,
                "partially_supported_claims": part_c,
                "unsupported_claims": unsup_c,
                "unverified_claims": unver_c,
                "grounding_score": g_score,
            }
        except Exception as ver_exc:
            logger.warning(f"Failed to verify comparison claims: {ver_exc}", exc_info=True)
            for s in sim_list:
                structured_sim.append({
                    "text": s,
                    "verification_status": "unverified",
                    "claim_type": "comparative_analysis",
                    "numerical_status": "not_applicable",
                    "citations": [],
                    "explanation": "Verification unavailable: unable to process claim evidence."
                })
            for d in diff_list:
                structured_diff.append({
                    "text": d,
                    "verification_status": "unverified",
                    "claim_type": "comparative_analysis",
                    "numerical_status": "not_applicable",
                    "citations": [],
                    "explanation": "Verification unavailable: unable to process claim evidence."
                })
            for c in contra_list:
                structured_contra.append({
                    "text": c,
                    "verification_status": "unverified",
                    "claim_type": "comparative_analysis",
                    "numerical_status": "not_applicable",
                    "citations": [],
                    "explanation": "Verification unavailable: unable to process claim evidence."
                })
            verified_claims = structured_sim + structured_diff + structured_contra
            verification_summary = {
                "total_claims": len(verified_claims),
                "supported_claims": 0,
                "partially_supported_claims": 0,
                "unsupported_claims": 0,
                "unverified_claims": len(verified_claims),
                "grounding_score": None,
            }

    return {
        "overview": _clean_str(parsed.get("overview")),
        "research_problem": _clean_str(parsed.get("research_problem") or parsed.get("problem")),
        "methodology_comparison": _clean_str(parsed.get("methodology_comparison") or parsed.get("methodology")),
        "approach": _clean_str(parsed.get("approach") or parsed.get("approaches")),
        "datasets": _clean_str(parsed.get("datasets") or parsed.get("dataset")),
        "results_comparison": _clean_str(parsed.get("results_comparison") or parsed.get("results")),
        "similarities": sim_list,
        "differences": diff_list,
        "contradictions_or_conflicts": contra_list,
        "key_takeaways": _clean_str(parsed.get("key_takeaways") or parsed.get("takeaways")),
        "documents": doc_metadata or [],
        "structured_similarities": structured_sim,
        "structured_differences": structured_diff,
        "structured_contradictions": structured_contra,
        "claims": verified_claims,
        "verification": verification_summary,
    }

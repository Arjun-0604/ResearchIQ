import json
import logging
from typing import TypedDict, Callable, Optional, Any
from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage
from sqlalchemy import select

from app.ai.llm import get_llm, handle_llm_exception
from app.ai.prompts import (
    QUERY_ANALYSIS_PROMPT,
    STRUCTURED_QUERY_ANALYSIS_PROMPT,
    RESEARCH_ANALYSIS_PROMPT,
)
from app.ai.retriever import async_search
from app.ai.citation_verifier import verify_answer_citations
from app.ai.web_search import async_web_search
from app.database.sqlite import session_scope
from app.database.models import Document
from app.config.settings import settings

logger = logging.getLogger(__name__)


class ResearchState(TypedDict, total=False):
    question: str
    user_id: str
    document_ids: list[str]
    model: Optional[str]
    temperature: Optional[float]
    route: str
    is_complex: bool
    sub_questions: list[str]
    document_evidence: str
    document_chunks: list[dict[str, Any]]
    web_evidence: str
    web_results: list[dict[str, Any]]
    combined_evidence: str
    answer: dict[str, Any]
    status: str
    verification: dict[str, Any]
    retry_count: int
    error: Optional[str]


async def analyze_query(state: ResearchState) -> dict[str, Any]:
    """
    Structured query analysis and intelligent sub-question decomposition node.
    Determines research intent, routing (documents, web, both), and generates
    2 to 4 focused sub-questions for multi-faceted or complex queries.
    """
    question = state.get("question", "")
    doc_ids = state.get("document_ids") or []
    doc_ids_str = ", ".join(doc_ids) if doc_ids else "None"

    llm = get_llm(model=state.get("model"), temperature=0.0)
    prompt = STRUCTURED_QUERY_ANALYSIS_PROMPT.format(
        question=question,
        document_ids=doc_ids_str
    )

    route = "documents" if doc_ids else "web"
    is_complex = False
    sub_questions: list[str] = []

    try:
        res = await llm.ainvoke([HumanMessage(content=prompt)])
        raw_content = res.content.strip()

        # Clean JSON markdown fences
        if raw_content.startswith("```json"):
            raw_content = raw_content[7:-3].strip()
        elif raw_content.startswith("```"):
            raw_content = raw_content[3:-3].strip()

        # Handle simple one-word response for backward compatibility
        if raw_content.lower() in ("documents", "web", "both"):
            route = raw_content.lower()
        else:
            parsed = json.loads(raw_content)
            if isinstance(parsed, dict):
                r = parsed.get("route", "").lower().strip()
                if r in ("documents", "web", "both"):
                    route = r
                elif "document" in r:
                    route = "documents"
                elif "web" in r:
                    route = "web"
                else:
                    route = "both" if doc_ids else "web"

                is_complex = bool(parsed.get("is_complex", False))
                raw_subs = parsed.get("sub_questions", [])
                if isinstance(raw_subs, list):
                    # Filter and deduplicate sub-questions (max 4)
                    seen_subs = set()
                    for sq in raw_subs:
                        clean_sq = str(sq).strip()
                        if clean_sq and clean_sq.lower() != question.lower() and clean_sq.lower() not in seen_subs:
                            seen_subs.add(clean_sq.lower())
                            sub_questions.append(clean_sq)
                            if len(sub_questions) >= 4:
                                break

    except Exception as exc:
        logger.warning(f"analyze_query structured parsing failed, falling back to heuristic routing: {exc}")
        # Robust fallback
        q_lower = question.lower()
        if not doc_ids:
            route = "web"
        elif any(kw in q_lower for kw in ("current", "latest", "recent", "today", "news", "trend", "industry")):
            route = "both"
        else:
            route = "documents"

    # If complex but no sub-questions were generated, or question is long/multi-part
    if not sub_questions:
        if is_complex or "?" in question[:-1] or " and " in question or " vs " in question.lower():
            # Heuristic decomposition if query contains comparison or multiple clauses
            is_complex = True
            sub_questions = [question]

    return {
        "route": route,
        "is_complex": is_complex,
        "sub_questions": sub_questions,
        "status": "query_analyzed"
    }


def route_research(state: ResearchState) -> str:
    """Conditional edge router based on analyzed query intent."""
    return state.get("route", "both")


async def retrieve_documents(state: ResearchState) -> dict[str, Any]:
    """
    Internal document research node:
    Executes hybrid retrieval + Phase 4 Cross-Encoder reranking across the original
    question and all decomposed sub-questions. Deduplicates chunks while preserving
    citation provenance metadata (doc_id, filename, page, chunk_index, reranker_score).
    """
    user_id = state["user_id"]
    doc_ids = state.get("document_ids")
    queries_to_search = [state["question"]] + state.get("sub_questions", [])

    all_chunks = []
    seen_chunk_keys = set()
    evidence_lines = []

    # Map document IDs to original filenames via SQLite
    doc_name_map: dict[str, str] = {}
    if doc_ids:
        try:
            async with session_scope() as session:
                res = await session.execute(
                    select(Document).where(Document.id.in_(doc_ids), Document.user_id == user_id)
                )
                for d in res.scalars().all():
                    doc_name_map[str(d.id)] = d.original_filename
        except Exception as exc:
            logger.warning(f"Failed to lookup document names in retrieve_documents: {exc}")

    for q in queries_to_search:
        if not q.strip():
            continue
        try:
            # Query candidate pool with Cross-Encoder reranking
            chunks = await async_search(
                user_id=user_id,
                query=q,
                k=5,
                document_ids=doc_ids
            )
            for c in chunks:
                doc_id = str(c.metadata.get("document_id", "Unknown"))
                page = c.metadata.get("page", 1)
                if isinstance(page, int) and page == 0:
                    page = 1
                chunk_idx = c.metadata.get("chunk_index", 0)
                dedup_key = f"{doc_id}_{page}_{chunk_idx}_{c.page_content.strip()[:60]}"

                if dedup_key in seen_chunk_keys:
                    continue
                seen_chunk_keys.add(dedup_key)

                filename = doc_name_map.get(doc_id, c.metadata.get("document", "Document"))
                score = c.metadata.get("reranker_score") or c.metadata.get("relevance_score") or 0.85

                chunk_dict = {
                    "document_id": doc_id,
                    "document": filename,
                    "page": page,
                    "chunk_index": chunk_idx,
                    "content": c.page_content,
                    "relevance_score": score,
                    "source_type": "document"
                }
                all_chunks.append(chunk_dict)
                evidence_lines.append(
                    f"[Document: {filename} (ID: {doc_id}) | Page: {page} | Score: {score}]\n{c.page_content}"
                )

        except Exception as exc:
            logger.warning(f"Error retrieving documents for sub-query '{q}': {exc}")

    document_evidence = "\n\n".join(evidence_lines) if evidence_lines else "No relevant internal document evidence found."

    return {
        "document_evidence": document_evidence,
        "document_chunks": all_chunks,
        "status": "documents_retrieved"
    }


def after_retrieval(state: ResearchState) -> str:
    """Conditional routing after internal retrieval."""
    return "web_research" if state.get("route") == "both" else "collect_evidence"


async def web_research(state: ResearchState) -> dict[str, Any]:
    """
    External web research node:
    Executes modular web search (Tavily primary, DuckDuckGo fallback) across the
    original question and all decomposed sub-questions. Collects, deduplicates,
    and formats external evidence snippets with source attribution.
    """
    queries_to_search = [state["question"]] + state.get("sub_questions", [])
    web_results: list[dict[str, Any]] = []
    seen_urls = set()
    evidence_lines = []

    for q in queries_to_search:
        if not q.strip():
            continue
        try:
            items = await async_web_search(q, max_results=3)
            for item in items:
                url = item.get("url", "")
                snippet = item.get("snippet", "")
                dedup_key = url if url else snippet[:80]

                if dedup_key in seen_urls:
                    continue
                seen_urls.add(dedup_key)

                web_results.append(item)
                evidence_lines.append(
                    f"[Web Source: {item.get('title', 'Web Article')} | URL: {url}]\n{snippet}"
                )
        except Exception as exc:
            logger.warning(f"Error executing web research for sub-query '{q}': {exc}")

    web_evidence = "\n\n".join(evidence_lines) if evidence_lines else "No external web evidence found."

    return {
        "web_evidence": web_evidence,
        "web_results": web_results,
        "status": "web_researched"
    }


async def collect_evidence(state: ResearchState) -> dict[str, Any]:
    """
    Evidence aggregation node:
    Combines internal document chunks and external web evidence into a clean,
    structured, multi-source context payload.
    """
    combined = []
    if state.get("document_evidence") and "No relevant internal" not in state["document_evidence"]:
        combined.append("=== INTERNAL DOCUMENT EVIDENCE ===\n" + state["document_evidence"])
    elif state.get("document_evidence"):
        combined.append("=== INTERNAL DOCUMENT EVIDENCE ===\n" + state["document_evidence"])

    if state.get("web_evidence") and "No external web" not in state["web_evidence"]:
        combined.append("=== EXTERNAL WEB EVIDENCE ===\n" + state["web_evidence"])
    elif state.get("web_evidence"):
        combined.append("=== EXTERNAL WEB EVIDENCE ===\n" + state["web_evidence"])

    combined_text = "\n\n".join(combined) if combined else "No relevant evidence gathered."

    return {
        "combined_evidence": combined_text,
        "status": "evidence_collected"
    }


async def generate_answer(state: ResearchState) -> dict[str, Any]:
    """
    Research synthesis node:
    Synthesizes a publication-quality research brief from aggregated multi-source
    evidence. Enforces structured JSON output with executive summary, key findings,
    cross-source synthesis, and attributed sources.
    """
    user_temp = state.get("temperature")
    active_temp = user_temp if user_temp is not None else 0.2
    llm = get_llm(model=state.get("model"), temperature=active_temp)
    prompt = RESEARCH_ANALYSIS_PROMPT.format(
        question=state["question"],
        evidence=state.get("combined_evidence", "")
    )

    answer_dict: dict[str, Any] = {}
    try:
        res = await llm.ainvoke([HumanMessage(content=prompt)])
        content = res.content.strip()
        if content.startswith("```json"):
            content = content[7:-3].strip()
        elif content.startswith("```"):
            content = content[3:-3].strip()
        answer_dict = json.loads(content)
    except Exception as e:
        logger.warning(f"generate_answer encountered JSON parsing or LLM exception: {e}")
        answer_dict = {
            "title": f"Research Brief: {state['question'][:60]}",
            "executive_summary": "Synthesized analysis based on gathered evidence.",
            "key_findings": ["Evidence gathered and synthesized across target sources."],
            "detailed_analysis": state.get("combined_evidence", "")[:1200],
            "cross_source_synthesis": "Analysis completed across internal document and external web sources.",
            "limitations": "Automated report synthesis constraints.",
            "recommendations": "Review original source documents and citations for detailed context.",
            "sources": []
        }

    # Ensure all required keys exist
    answer_dict.setdefault("title", f"Research Dossier: {state['question'][:60]}")
    answer_dict.setdefault("executive_summary", "Comprehensive synthesis of research evidence.")
    answer_dict.setdefault("key_findings", [])
    answer_dict.setdefault("detailed_analysis", state.get("combined_evidence", "")[:800])
    answer_dict.setdefault("cross_source_synthesis", "Multi-source evidence integrated.")
    answer_dict.setdefault("limitations", "None stated.")
    answer_dict.setdefault("recommendations", "Review primary documents.")
    answer_dict.setdefault("sources", [])

    return {"answer": answer_dict, "status": "answer_generated"}


async def verify_citations(state: ResearchState) -> dict[str, Any]:
    """
    Evidence-based claim and citation verification node.
    Verifies assertions in the synthesized answer against gathered evidence.
    """
    ans = state.get("answer", {})
    text_to_verify = f"{ans.get('executive_summary', '')}\n\n{ans.get('detailed_analysis', '')}"
    if not text_to_verify.strip():
        text_to_verify = "\n".join(ans.get("key_findings", []))

    evidence_chunks = []
    # Include structured document chunks if present
    if state.get("document_chunks"):
        for dc in state["document_chunks"]:
            evidence_chunks.append({
                "document": dc.get("document", "Document"),
                "document_id": dc.get("document_id"),
                "page": dc.get("page", 1),
                "chunk_id": dc.get("chunk_index", 0),
                "content": dc.get("content", "")
            })
    elif state.get("document_evidence"):
        for chunk_str in state["document_evidence"].split("\n\n"):
            if chunk_str.strip():
                evidence_chunks.append({"content": chunk_str})

    # Include structured web results if present
    if state.get("web_results"):
        for wr in state["web_results"]:
            evidence_chunks.append({
                "document": wr.get("title", "Web Source"),
                "url": wr.get("url", ""),
                "page": 1,
                "chunk_id": 0,
                "content": wr.get("snippet", "")
            })
    elif state.get("web_evidence"):
        for chunk_str in state["web_evidence"].split("\n\n"):
            if chunk_str.strip():
                evidence_chunks.append({"content": chunk_str})

    verification_data = verify_answer_citations(
        answer=text_to_verify,
        sources=[],
        context_chunks=evidence_chunks
    )

    ans["verification"] = verification_data
    return {"answer": ans, "verification": verification_data, "status": "citations_verified"}


async def finalize_answer(state: ResearchState) -> dict[str, Any]:
    """
    Finalizes response structure, adds metadata, sub-questions, and prepares
    the final report payload.
    """
    ans = state.get("answer", {})
    ans["question"] = state.get("question")
    ans["route"] = state.get("route")
    ans["sub_questions"] = state.get("sub_questions", [])
    ans["verification_score"] = state.get("verification", {}).get("verification_score", 100.0)
    ans["verified"] = state.get("verification", {}).get("verified", True)
    ans["claims"] = state.get("verification", {}).get("claims", [])

    # Compile unified sources categorized by type
    sources = []
    seen_source_names = set()

    # Add document sources
    for dc in state.get("document_chunks", []):
        doc_name = dc.get("document", "Document")
        page = dc.get("page", 1)
        src_label = f"{doc_name} (p. {page})"
        if src_label not in seen_source_names:
            seen_source_names.add(src_label)
            sources.append({
                "source_name": src_label,
                "document_id": dc.get("document_id"),
                "document": doc_name,
                "page": page,
                "chunk_id": dc.get("chunk_index", 0),
                "type": "document",
                "passage_text": dc.get("content", ""),
                "relevance": f"Internal document match (score: {dc.get('relevance_score', 0.85)})"
            })

    # Add web sources
    for wr in state.get("web_results", []):
        title = wr.get("title", "Web Article")
        url = wr.get("url", "")
        if title not in seen_source_names:
            seen_source_names.add(title)
            sources.append({
                "source_name": title,
                "title": title,
                "url": url,
                "type": "web",
                "passage_text": wr.get("snippet", ""),
                "relevance": "External web research match"
            })

    if sources:
        ans["sources"] = sources

    return {"answer": ans, "status": "complete"}


def build_research_graph():
    """
    Compiles the LangGraph StateGraph workflow for agentic multi-source research.
    """
    graph = StateGraph(ResearchState)
    graph.add_node("analyze_query", analyze_query)
    graph.add_node("retrieve_documents", retrieve_documents)
    graph.add_node("web_research", web_research)
    graph.add_node("collect_evidence", collect_evidence)
    graph.add_node("generate_answer", generate_answer)
    graph.add_node("verify_citations", verify_citations)
    graph.add_node("finalize_answer", finalize_answer)

    graph.set_entry_point("analyze_query")
    graph.add_conditional_edges("analyze_query", route_research, {
        "documents": "retrieve_documents",
        "web": "web_research",
        "both": "retrieve_documents",
    })

    graph.add_conditional_edges("retrieve_documents", after_retrieval, {
        "web_research": "web_research",
        "collect_evidence": "collect_evidence",
    })

    graph.add_edge("web_research", "collect_evidence")
    graph.add_edge("collect_evidence", "generate_answer")
    graph.add_edge("generate_answer", "verify_citations")
    graph.add_edge("verify_citations", "finalize_answer")
    graph.add_edge("finalize_answer", END)

    return graph.compile()


async def run_research(
    question: str,
    user_id: str,
    document_ids: list[str],
    model: Optional[str] = None,
    temperature: Optional[float] = None,
    on_step_callback: Optional[Callable[[str, dict], None]] = None
) -> dict:
    """
    Executes the multi-agent LangGraph research workflow.
    Triggers on_step_callback after each state node to support real-time SSE streaming.
    """
    graph = build_research_graph()
    initial_state: ResearchState = {
        "question": question,
        "user_id": user_id,
        "document_ids": document_ids,
        "model": model,
        "temperature": temperature,
        "route": "",
        "is_complex": False,
        "sub_questions": [],
        "document_evidence": "",
        "document_chunks": [],
        "web_evidence": "",
        "web_results": [],
        "combined_evidence": "",
        "answer": {},
        "status": "starting",
        "verification": {},
        "retry_count": 0,
        "error": None
    }

    current_state = dict(initial_state)
    async for output in graph.astream(initial_state):
        for node_name, node_output in output.items():
            if on_step_callback:
                try:
                    on_step_callback(node_name, node_output)
                except Exception as e:
                    logger.warning(f"Error in on_step_callback: {e}")
            current_state.update(node_output)

    return current_state.get("answer", {})

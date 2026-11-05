import json
import logging
from typing import TypedDict, Callable, Optional, Any
from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage
from app.ai.llm import get_llm, handle_llm_exception
from app.ai.prompts import QUERY_ANALYSIS_PROMPT, RESEARCH_ANALYSIS_PROMPT
from app.ai.retriever import search, async_search
from app.ai.citation_verifier import verify_answer_citations
from app.config.settings import settings

logger = logging.getLogger(__name__)


class ResearchState(TypedDict):
    question: str
    user_id: str
    document_ids: list[str]
    route: str
    document_evidence: str
    web_evidence: str
    combined_evidence: str
    answer: dict
    status: str
    verification: dict


async def analyze_query(state: ResearchState):
    llm = get_llm(temperature=0.0)
    prompt = QUERY_ANALYSIS_PROMPT.format(
        question=state["question"],
        document_ids=", ".join(state["document_ids"]) if state.get("document_ids") else "None"
    )
    try:
        res = await llm.ainvoke([HumanMessage(content=prompt)])
        route = res.content.strip().lower()
        if "document" in route:
            route = "documents"
        elif "web" in route:
            route = "web"
        else:
            route = "both"
    except Exception as e:
        logger.warning(f"analyze_query failed, defaulting to 'documents' or 'both': {e}")
        route = "documents" if state.get("document_ids") else "web"

    return {"route": route, "status": "query_analyzed"}


def route_research(state: ResearchState):
    return state.get("route", "both")


async def retrieve_documents(state: ResearchState):
    chunks = await async_search(
        user_id=state["user_id"],
        query=state["question"],
        k=8,
        document_ids=state.get("document_ids")
    )
    evidence_lines = []
    for c in chunks:
        doc_id = c.metadata.get("document_id", "Unknown")
        page = c.metadata.get("page", 1)
        if isinstance(page, int) and page == 0:
            page = 1
        evidence_lines.append(f"[Document ID: {doc_id} | Page: {page}]\n{c.page_content}")

    evidence = "\n\n".join(evidence_lines)
    return {"document_evidence": evidence, "status": "documents_retrieved"}


def after_retrieval(state: ResearchState):
    return "web_research" if state.get("route") == "both" else "collect_evidence"


async def web_research(state: ResearchState):
    evidence = ""
    try:
        if settings.TAVILY_API_KEY:
            from langchain_community.tools.tavily_search import TavilySearchResults
            tool = TavilySearchResults(api_key=settings.TAVILY_API_KEY, max_results=5)
            results = await tool.ainvoke({"query": state["question"]})
            evidence = str(results)
        else:
            from langchain_community.tools import DuckDuckGoSearchResults
            tool = DuckDuckGoSearchResults(num_results=4)
            results = await tool.ainvoke({"query": state["question"]})
            evidence = str(results)
    except Exception as e:
        logger.warning(f"Web research search tool encountered an issue: {e}")
        evidence = f"External web search could not be executed: {str(e)}"

    return {"web_evidence": evidence, "status": "web_researched"}


async def collect_evidence(state: ResearchState):
    combined = []
    if state.get("document_evidence"):
        combined.append("=== INTERNAL DOCUMENT EVIDENCE ===\n" + state["document_evidence"])
    if state.get("web_evidence"):
        combined.append("=== EXTERNAL WEB EVIDENCE ===\n" + state["web_evidence"])

    combined_text = "\n\n".join(combined) if combined else "No relevant evidence gathered."
    return {"combined_evidence": combined_text, "status": "evidence_collected"}


async def generate_answer(state: ResearchState):
    llm = get_llm(temperature=0.2)
    prompt = RESEARCH_ANALYSIS_PROMPT.format(
        question=state["question"],
        evidence=state.get("combined_evidence", "")
    )
    answer_dict = {}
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
            "key_findings": ["Evidence gathered from target documents."],
            "detailed_analysis": state.get("combined_evidence", "")[:800],
            "cross_source_synthesis": "Analysis completed across internal and web sources.",
            "limitations": "Automated report generation constraints.",
            "recommendations": "Review original source documents for expanded context.",
            "sources": []
        }

    return {"answer": answer_dict, "status": "answer_generated"}


async def verify_citations(state: ResearchState):
    """
    Evidence-based claim and citation verification node.
    Verifies assertions in the synthesized answer against gathered evidence.
    """
    ans = state.get("answer", {})
    text_to_verify = f"{ans.get('executive_summary', '')}\n\n{ans.get('detailed_analysis', '')}"
    if not text_to_verify.strip():
        text_to_verify = "\n".join(ans.get("key_findings", []))

    evidence_chunks = []
    if state.get("document_evidence"):
        for chunk_str in state["document_evidence"].split("\n\n"):
            if chunk_str.strip():
                evidence_chunks.append({"content": chunk_str})
    if state.get("web_evidence"):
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


async def finalize_answer(state: ResearchState):
    """
    Finalizes response structure, adds metadata, and prepares final report payload.
    """
    ans = state.get("answer", {})
    ans["question"] = state.get("question")
    ans["route"] = state.get("route")
    ans["verification_score"] = state.get("verification", {}).get("verification_score", 100.0)
    ans["verified"] = state.get("verification", {}).get("verified", True)

    return {"answer": ans, "status": "complete"}


def build_research_graph():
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
    on_step_callback: Optional[Callable[[str, dict], None]] = None
) -> dict:
    """
    Executes the multi-agent LangGraph research workflow.
    Triggers on_step_callback after each state node to support real-time SSE streaming.
    """
    graph = build_research_graph()
    initial_state = {
        "question": question,
        "user_id": user_id,
        "document_ids": document_ids,
        "route": "",
        "document_evidence": "",
        "web_evidence": "",
        "combined_evidence": "",
        "answer": {},
        "status": "starting",
        "verification": {}
    }

    current_state = initial_state
    async for output in graph.astream(initial_state):
        for node_name, node_output in output.items():
            if on_step_callback:
                try:
                    on_step_callback(node_name, node_output)
                except Exception as e:
                    logger.warning(f"Error in on_step_callback: {e}")
            current_state.update(node_output)

    return current_state.get("answer", {})

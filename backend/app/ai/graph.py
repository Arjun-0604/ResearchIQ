import json
from typing import TypedDict
from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage
from app.ai.llm import get_llm
from app.ai.prompts import QUERY_ANALYSIS_PROMPT, RESEARCH_ANALYSIS_PROMPT
from app.ai.retriever import search
from app.config.settings import settings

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

async def analyze_query(state: ResearchState):
    llm = get_llm()
    prompt = QUERY_ANALYSIS_PROMPT.format(
        question=state["question"],
        document_ids=", ".join(state["document_ids"]) if state["document_ids"] else "None"
    )
    res = await llm.ainvoke([HumanMessage(content=prompt)])
    route = res.content.strip().lower()
    if route not in ["documents", "web", "both"]:
        route = "both"
    return {"route": route, "status": "analyzing"}

def route_research(state: ResearchState):
    return state["route"]

async def retrieve_documents(state: ResearchState):
    chunks = search(state["user_id"], state["question"], k=10, document_ids=state.get("document_ids"))
    evidence = "\n\n".join([f"Document {c.metadata.get('document_id')} (Page {c.metadata.get('page')}):\n{c.page_content}" for c in chunks])
    return {"document_evidence": evidence, "status": "retrieving"}

def after_retrieval(state: ResearchState):
    return "web_research" if state.get("route") == "both" else "collect_evidence"

async def web_research(state: ResearchState):
    evidence = ""
    try:
        if settings.TAVILY_API_KEY:
            from langchain_community.tools.tavily_search import TavilySearchResults
            tool = TavilySearchResults(api_key=settings.TAVILY_API_KEY)
            results = await tool.ainvoke({"query": state["question"]})
        else:
            from langchain_community.tools import DuckDuckGoSearchResults
            tool = DuckDuckGoSearchResults()
            results = await tool.ainvoke({"query": state["question"]})
        evidence = str(results)
    except Exception as e:
        evidence = f"Web search failed: {str(e)}"
    return {"web_evidence": evidence, "status": "researching"}

async def collect_evidence(state: ResearchState):
    combined = []
    if state.get("document_evidence"):
        combined.append("--- Document Evidence ---\n" + state["document_evidence"])
    if state.get("web_evidence"):
        combined.append("--- Web Evidence ---\n" + state["web_evidence"])
    return {"combined_evidence": "\n\n".join(combined), "status": "collecting"}

async def generate_answer(state: ResearchState):
    llm = get_llm()
    prompt = RESEARCH_ANALYSIS_PROMPT.format(
        question=state["question"],
        evidence=state.get("combined_evidence", "")
    )
    res = await llm.ainvoke([HumanMessage(content=prompt)])
    answer_dict = {}
    try:
        content = res.content.strip()
        if content.startswith("```json"):
            content = content[7:-3].strip()
        answer_dict = json.loads(content)
    except Exception:
        pass
    return {"answer": answer_dict, "status": "generating"}

async def verify_citations(state: ResearchState):
    return {"status": "verifying"}

async def finalize_answer(state: ResearchState):
    return {"status": "complete"}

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

async def run_research(question: str, user_id: str, document_ids: list[str]) -> dict:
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
        "status": "starting"
    }
    final_state = await graph.ainvoke(initial_state)
    return final_state.get("answer", {})

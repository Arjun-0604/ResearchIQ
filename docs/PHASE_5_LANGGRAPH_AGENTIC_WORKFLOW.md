# ResearchIQ — Phase 5: LangGraph Agentic Research Workflow Architecture & Specification

## 1. Executive Summary

Phase 5 introduces an enterprise-grade agentic research workflow into **ResearchIQ**, orchestrating multi-step query decomposition, hybrid multi-query retrieval, external web research, evidence synthesis, claim-level citation verification, and real-time Server-Sent Events (SSE) telemetry.

Built on **LangGraph**, the agentic engine transitions ResearchIQ from single-pass retrieval-augmented generation (RAG) into an autonomous, self-evaluating multi-agent pipeline capable of addressing both targeted questions and complex multi-part research inquiries.

---

## 2. Graph Topology & State Architecture

### 2.1 Mermaid Workflow Diagram

```mermaid
flowchart TD
    START([__start__]) --> analyze_query[Node 1: analyze_query]
    
    analyze_query --> route_condition{Route Branching}
    route_condition -- "documents" --> retrieve_docs[Node 2: retrieve_documents]
    route_condition -- "web" --> web_res[Node 3: web_research]
    route_condition -- "both" --> retrieve_docs
    
    retrieve_docs --> check_both{Route == both?}
    check_both -- Yes --> web_res
    check_both -- No --> collect_ev[Node 4: collect_evidence]
    
    web_res --> collect_ev
    
    collect_ev --> gen_ans[Node 5: generate_answer]
    gen_ans --> ver_cit[Node 6: verify_citations]
    ver_cit --> fin_ans[Node 7: finalize_answer]
    fin_ans --> END([__end__])

    classDef nodeStyle fill:#1e293b,stroke:#3b82f6,stroke-width:2px,color:#f8fafc;
    classDef branchStyle fill:#0f172a,stroke:#8b5cf6,stroke-width:2px,color:#f8fafc;
    class analyze_query,retrieve_docs,web_res,collect_ev,gen_ans,ver_cit,fin_ans nodeStyle;
    class route_condition,check_both branchStyle;
```

---

### 2.2 ResearchState Schema & Type Specifications

The workflow is strongly typed via Python's `typing.TypedDict` and `typing.Annotated`, using LangGraph operators to preserve immutable functional state:

```python
class ResearchState(TypedDict):
    # User Inputs & Ingestion Context
    topic: str
    user_id: str
    document_ids: Optional[List[str]]
    
    # Query Analysis & Decomposition
    sub_questions: List[str]
    is_complex: bool
    route: str  # Literal["documents", "web", "both"]
    
    # Knowledge Retrieval Streams
    document_chunks: List[Dict[str, Any]]
    web_results: List[Dict[str, Any]]
    evidence: List[Dict[str, Any]]
    
    # Synthesis & Attribution
    preliminary_answer: Optional[str]
    final_answer: Optional[Dict[str, Any]]
    citations: List[Dict[str, Any]]
    verification_result: Optional[Dict[str, Any]]
    
    # Execution Lifecycle & Telemetry
    steps_completed: List[str]
    error: Optional[str]
```

---

## 3. Node Responsibilities & Execution Semantics

| Node | Purpose | Execution Logic & Error Handlers |
|---|---|---|
| **1. `analyze_query`** | Analyzes user topic/inquiry using structured JSON parsing. Determines route (`documents`, `web`, `both`), complexity flag (`is_complex`), and extracts 2–4 targeted sub-questions. | Employs `STRUCTURED_QUERY_ANALYSIS_PROMPT`. Strips markdown code blocks (`json...`). Fallback: defaults to single query and `'both'` route on parse failures. Emits SSE event: `sub_questions` and `analyzed`. |
| **2. `retrieve_documents`** | Multi-query internal document retrieval with deduplication and Phase 4 Cross-Encoder reranking. | Executes hybrid retrieval across primary topic + all sub-questions. Deduplicates chunks by `chunk_id` and content fingerprint. Re-ranks top chunks with Cross-Encoder. Emits SSE event: `retrieving`. |
| **3. `web_research`** | External multi-query web retrieval using modular search providers. | Queries Tavily API (primary) or DuckDuckGo (fallback) for topic and sub-questions. Deduplicates results by normalized URL. Formats snippets with titles and metadata. Emits SSE event: `searching_web`. |
| **4. `collect_evidence`** | Consolidates and normalizes multi-source evidence. | Merges document chunks and web snippets into unified `evidence` payload. Annotates source types (`document` vs `web`) and retains citation markers. Emits SSE event: `evidence_collected`. |
| **5. `generate_answer`** | Grounded research synthesis with explicit citation references. | Utilizes `RESEARCH_SYNTHESIS_PROMPT` to synthesize structured response covering executive summary, detailed analysis, and source mapping. Emits SSE event: `synthesizing`. |
| **6. `verify_citations`** | Claim-level semantic grounding audit. | Invokes Phase 4 `verify_answer_citations` across extracted claims against provided evidence. Attaches semantic similarity and hallucination scores. Emits SSE event: `verifying`. |
| **7. `finalize_answer`** | Final assembly, metadata enrichment, and persistence. | Assembles final response payload with categorized sources, verification score, decomposed sub-questions, and marks execution complete. Emits SSE event: `completed`. |

---

## 4. Query Decomposition Strategy

Complex research prompts often require multi-faceted investigation across distinct sub-topics. ResearchIQ prompts the LLM to output:
```json
{
  "is_complex": true,
  "route": "both",
  "sub_questions": [
    "What are the core technical specifications and throughput limits?",
    "How does the security model enforce zero-trust isolation?",
    "What are the known failure modes and fallback behaviors?"
  ]
}
```
- For straightforward queries (`is_complex: false`), `sub_questions` is empty (`[]`), bypassing multi-query overhead and executing direct single-query retrieval.
- Sub-questions are emitted immediately over SSE to give the user transparent, real-time insight into the agent's analytical thought process.

---

## 5. Web Search Provider Architecture

Implemented in `backend/app/ai/web_search.py`, external search employs a robust dual-strategy fallback:

```
                  ┌──────────────────────┐
                  │ async_web_search()   │
                  └──────────┬───────────┘
                             │
               Is TAVILY_API_KEY present?
                     /                \
                   Yes                 No / Error
                   /                    \
     ┌────────────────────────┐    ┌─────────────────────────┐
     │ Tavily Search API      │    │ DuckDuckGo HTML Engine  │
     │ - Real-time web index  │    │ - Fallback HTTP queries │
     │ - Deep content chunks  │    │ - Snippet extraction    │
     └─────────────┬──────────┘    └────────────┬────────────┘
                   │                            │
                   └─────────────┬──────────────┘
                                 │
                   ┌─────────────▼──────────────┐
                   │ Deduplication by URL       │
                   │ Format: Title, URL, Snippet│
                   └────────────────────────────┘
```

- **Tavily API**: Primary high-fidelity search engine tuned for LLM RAG pipelines.
- **DuckDuckGo**: High-resilience fallback utilizing DuckDuckGo HTML scraping or DuckDuckGo Search API when API keys are unconfigured or rate-limited.
- **Deduplication**: Results are tracked by normalized canonical URL to prevent redundant context injection.

---

## 6. Server-Sent Events (SSE) Protocol & Frontend Integration

### 6.1 Event Stream Mapping

| Step Index | Phase / Step Name | SSE Event Payload |
|---|---|---|
| 1 | Query Analysis | `{"type": "step", "step": "analyzing", "sub_questions": [...]}` |
| 2 | Document Retrieval | `{"type": "step", "step": "retrieving", "document_chunks_count": N}` |
| 3 | Web Research | `{"type": "step", "step": "searching_web", "web_results_count": M}` |
| 4 | Evidence Aggregation | `{"type": "step", "step": "collecting_evidence", "evidence_count": N+M}` |
| 5 | Synthesis | `{"type": "step", "step": "synthesizing"}` |
| 6 | Citation Verification | `{"type": "step", "step": "verifying", "verification": {...}}` |
| 7 | Completion | `{"type": "step", "step": "completed", "result": {...}}` |

### 6.2 Frontend Visualization in `Research.jsx`

- **7-Stage Progress Stepper**: Accurately tracks all 7 workflow stages with real-time status indicators (pending, active, completed).
- **Sub-Question Decomposition Accordion**: Prominently displays decomposed research sub-questions with badge numbers and clean cards.
- **Categorized Evidence Drawer**:
  - **Internal Documents**: Displays document name, page badge, relevance score, and text excerpt.
  - **External Web Sources**: Displays web globe icon, clickable domain link, page title, and external snippet.
- **Citation Veracity Badge**: Real-time confidence score reflecting claim-level semantic grounding.

---

## 7. Quality Assurance & Test Verification

### 7.1 Backend Unit & Integration Tests (`backend/tests/test_research_graph.py`)

All 10 Phase 5 specific tests pass:
1. `test_analyze_query_structured_json_with_decomposition`: Verifies structured JSON parsing, complexity detection, and sub-question generation.
2. `test_analyze_query_simple_question_no_sub_questions`: Verifies clean single-query path without unnecessary decomposition.
3. `test_analyze_query_documents_route_backward_compatible`: Verifies fallback parsing when LLM outputs plain text or invalid JSON.
4. `test_retrieve_documents_multi_query_and_deduplication`: Verifies deduplication and Cross-Encoder reranking across multi-query document retrieval.
5. `test_web_research_node_collects_and_deduplicates`: Verifies web search execution and URL deduplication.
6. `test_collect_evidence_aggregates_both_sources`: Verifies combining internal and external streams with metadata preservation.
7. `test_verify_citations_node_attaches_verification_data`: Verifies integration of claim-level citation verification node.
8. `test_finalize_answer_marks_complete_and_categorizes_sources`: Verifies final payload packaging, status marking, and source categorization.
9. `test_build_research_graph_compiles`: Verifies compilation of LangGraph StateGraph with conditional edges.
10. `test_full_graph_execution_with_sse_callbacks`: End-to-end multi-step graph execution with async callbacks.

### 7.2 Full Backend Regression Suite

- **Pytest Suite**: **98 passed, 0 failed, 1 warning in 58.48s** across all test suites (Phases 1 through 5).
- Zero database or schema regressions.

### 7.3 Frontend Production Build & E2E Validation

- **Vite Production Build**: **1757 modules transformed, 0 errors in 7.75s**.
- **Playwright E2E Suite**: **10 passed in 20.9s** covering complete user journeys.


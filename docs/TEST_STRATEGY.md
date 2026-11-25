# 🛡️ ResearchIQ — Senior QA Test Strategy & Quality Plan

**Document Version:** 1.0.0  
**Target Application:** ResearchIQ (AI Research Document Agent)  
**QA Leadership:** Senior QA Engineering Team (Roles: QA Lead, Backend Test Engineer, Frontend/E2E Engineer, Security Engineer, Performance Engineer, AI/RAG Evaluation Engineer, DevOps Engineer)  
**Execution Objective:** Establish an exhaustive, evidence-based quality framework to determine production release readiness.

---

## 1. Scope & System Under Test (SUT)

ResearchIQ is a full-stack, agentic document intelligence system featuring:
- **Backend:** FastAPI (Python 3.12), asynchronous SQLAlchemy with SQLite in Write-Ahead Logging (WAL) mode, and ChromaDB ($d=384$ dense vector embeddings).
- **Frontend:** React 18 SPA (Vite, Tailwind CSS, Lucide icons, `pdfjs-dist` dual-pane viewer with canvas bounding-box text highlights).
- **AI & RAG Engine:** Hybrid dense (70%) + lexical n-gram (30%) candidate retrieval, `ms-marco-MiniLM-L-6-v2` Cross-Encoder neural reranking with circuit breaker, claim-level Natural Language Inference (NLI) verification, and LangGraph cyclic state machine.
- **Deployment:** Production containerization via Docker Compose (FastAPI backend + NGINX reverse proxy).

### In-Scope Dimensions:
1. **Functional Quality:** Ingestion, OCR fallback, document comparison, multi-format report exports (PDF, DOCX, MD), multi-step research agent, SSE streaming.
2. **Static Code Quality:** Linting, type checks, dependency vulnerabilities (`pip-audit`, `npm audit`), secret exposure scans, `.gitignore` validation.
3. **API Contract & Robustness:** OpenAPI spec conformance, input validation boundaries, negative status code mappings, structured error bodies.
4. **Security & OWASP Hardening:** Cross-tenant isolation (IDOR), vector collection segregation, brute-force & password hashing, prompt injection delimiters, path traversal, CSP directives.
5. **Performance & Concurrency:** Concurrency up to 50 users, SQLite WAL write contention, PDF ingestion scaling (1 to 100 pages), fault injection, connection leak analysis.
6. **AI/RAG Evaluation:** Groundedness, citation accuracy, MRR@K, hit rate@K, unanswerable query handling, prompt injection in PDFs.
7. **End-to-End User Experience:** 12 browser journeys, responsive layouts (375px, 768px, 1440px), accessibility, state handling.
8. **DevOps & Release Integrity:** Non-root Docker execution, persistent named volumes, clean build reproducibility, CI workflow secrets isolation.

---

## 2. QA Roles & Ownership Matrix

| QA Role | Primary Ownership & Responsibilities |
|:---|:---|
| **QA Lead** | Test strategy, traceability matrix, defect triage, GO/NO-GO release governance. |
| **Backend Test Engineer** | Unit/integration testing (pytest), SQLite WAL concurrency, transactional integrity, service contracts. |
| **Frontend/E2E Engineer** | Playwright user journeys, responsive viewports, accessibility, toast/error boundaries, PDF canvas rendering. |
| **Security Engineer** | OWASP vulnerabilities, tenant boundary enforcement, JWT lifecycle, SQL/prompt injection, CSP. |
| **Performance Engineer** | Locust/asyncio load testing (10-100 users), SQLite lock profiling, fault injection, soak testing. |
| **AI/RAG Evaluation Engineer** | Golden evaluation dataset, retrieval precision, MRR, citation provenance, summarization metrics. |
| **DevOps Engineer** | Docker multi-stage builds, NGINX reverse proxy, persistent volume data survival, CI/CD workflows. |

---

## 3. Risk Assessment Matrix (Ranked by Impact × Likelihood)

| Risk ID | Risk Description | Severity / Impact (1-5) | Likelihood (1-5) | Risk Score (I × L) | Mitigation Strategy |
|:---:|:---|:---:|:---:|:---:|:---|
| **R-01** | Cross-tenant data leakage in ChromaDB or SQLite | 5 (Critical) | 2 (Low) | **10** | Explicit user ID validation, isolated collections `user_{user_id}_docs`, automated IDOR tests. |
| **R-02** | SQLite `database is locked` error under concurrent writes | 4 (High) | 3 (Med) | **12** | Enforce WAL mode (`PRAGMA journal_mode=WAL;`), busy timeout (30s), short transactions. |
| **R-03** | LLM hallucination / ungrounded citations in synthesis | 4 (High) | 3 (Med) | **12** | Claim decomposition, NLI entailment threshold ($\ge 0.70$), provenance coordinate checks. |
| **R-04** | OCR engine failure / resource starvation on large scanned PDFs | 3 (Med) | 3 (Med) | **9** | Minimum text density threshold check, memory limits, graceful failure status. |
| **R-05** | Upstream LLM provider HTTP 429 quota exhaustion | 4 (High) | 4 (High) | **16** | Explicit 502/429 mapping, mock-first test harness, zero-code local inference fallback (Ollama). |
| **R-06** | Prompt injection attacks embedded inside uploaded PDFs | 4 (High) | 2 (Low) | **8** | XML boundary delimiters (`<untrusted_document_context>`), sanitization regex. |
| **R-07** | Client disconnect or SSE streaming thread leak | 3 (Med) | 2 (Low) | **6** | Async generator cancellation detection, Uvicorn connection timeout handling. |
| **R-08** | Secret or credential leakage in git history or docker image | 5 (Critical) | 1 (Low) | **5** | Automated git secret scanning, multi-stage docker builds without `.env` copying. |

---

## 4. Test Levels & Execution Harnesses

```
┌────────────────────────────────────────────────────────┐
│                     E2E Journeys                       │  Level 4: Playwright (12 Specs)
│             (Playwright Headless Browser)              │  UI States, Deep-linking, Accessibility
├────────────────────────────────────────────────────────┤
│           Security, Performance & RAG Eval             │  Level 3: OWASP Injection, IDOR,
│         (Asyncio Load, Golden RAG Benchmarks)          │  Locust Load (10-100 users), NLI Eval
├────────────────────────────────────────────────────────┤
│            API Contract & Integration Tests            │  Level 2: FastAPI TestClient, SQLite WAL,
│       (Pytest, AsyncEngine, Temp SQLite/Chroma)        │  ChromaDB Tenant Isolation
├────────────────────────────────────────────────────────┤
│                   Unit & Static Gates                  │  Level 1: Pytest Unit, Flake8, ESLint,
│           (Pip-audit, NPM Audit, Secret Scans)         │  Pip-audit, Git secret scanner
└────────────────────────────────────────────────────────┘
```

---

## 5. Entry & Exit Criteria

### Entry Criteria for Release Testing:
1. Docker Compose stack builds cleanly and both containers report `Up (healthy)`.
2. Clean working tree with zero unauthorized code changes.
3. Test environment completely isolated from real production database (`test_*.db`) and real user uploads.
4. Golden evaluation dataset prepared with ground-truth facts.

### Exit Criteria (GO Verdict Requirements):
1. **Zero Open Critical or High Defects:** All blocking bugs logged, patched, and regression-tested.
2. **Automated Test Coverage:** $\ge 80\%$ statement and branch coverage across routes and services.
3. **100% Core Test Pass Rate:** Backend pytest suite and Playwright E2E suites passing cleanly.
4. **Secret Hygiene:** 0 secrets found in git working tree, commits, or container images.
5. **Data Isolation:** Zero cross-tenant data leakage verified across all endpoints.
6. **Documentation Veracity:** 100% alignment between code implementation and documented claims.

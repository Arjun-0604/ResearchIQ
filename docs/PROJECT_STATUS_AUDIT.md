# 📋 ResearchIQ (AI Research Document Agent) — Comprehensive Engineering & Product Status Audit

**Audit Date:** November 24, 2026  
**Auditor:** Senior Engineering Lead & Product Reviewer  
**Repository Branch:** `phase-8/final-release-deployment`  
**Git HEAD Commit:** `3e3c1b4` (Docs remediation series: `4406c0e` → `ed3724b` → `da5fbb3` → `d752d9c` → `3e3c1b4`)  
**Target Scope:** Entire project from initial commit (`f86fa68`, 2026-11-01) to current HEAD (`3e3c1b4`, 2026-11-24)  

---

## 1. Executive Summary

ResearchIQ is a full-stack AI document interrogation platform featuring local dense embeddings, hybrid retrieval, cross-encoder neural reranking, LangGraph multi-agent research, and citation verification with visual PDF highlighting.
The codebase demonstrates advanced architectural maturity, solid multi-tenant security isolation, and an impressive automated testing harness (166 backend tests, 12 Playwright user journeys).
However, the project is currently a **high-caliber portfolio / prototype system**, not a production-ready enterprise SaaS.
Key production blockers include SQLite WAL single-writer concurrency limits, in-memory single-process rate limiting, absence of an asynchronous background worker queue (Celery/Redis) for PDF ingestion and deep research, and stateless 24-hour JWTs without refresh rotation or server-side revocation.
Several UI features are partially decoupled: the Settings AI model selector is cosmetic/unpersisted, document comparison samples only 8 arbitrary chunks, and the visual PDF provenance viewer is wired only into Research tasks, not interactive Chat.
With targeted investments in database scaling (PostgreSQL), background job orchestration, and full endpoint parity, ResearchIQ can transition into a viable commercial product.

---

## 2. Overall Score & Category Scorecard

| Dimension | Score (1–10) | Rating | Key Justification / Evidence |
|:---|:---:|:---:|:---|
| **Architecture & Code Quality** | **7.5 / 10** | Strong | Clean FastAPI modularization, async SQLAlchemy, explicit lifespan lifecycle (`main.py:16-36`). Deducted for relative path resolution (`settings.py:8-18`) causing directory duplication across execution contexts. |
| **Security & Multi-Tenancy** | **8.0 / 10** | Strong | Strict cross-tenant IDOR checks on all routes (`test_phase7_security_hardening.py`), sliding-window rate limiting (`middleware/security.py`), non-root container (`backend/Dockerfile:26`), XML prompt escaping. Deducted for no-op logout (`auth.py:23-25`) and absence of token blacklist/refresh rotation. |
| **Test Coverage & Test Quality** | **7.5 / 10** | Strong | 166 passing tests, 70% backend line/branch coverage (`docs/QA_REPORT.md:63-94`), 12 Playwright journeys, fault injection suite (`test_resilience_fault_injection.py`). Deducted for low unit coverage on chat streaming (`routes/chat.py`: 10%) and frontend lack of standalone ESLint runner. |
| **AI & RAG Subsystem Quality** | **7.0 / 10** | Solid | 70/30 dense-lexical hybrid fusion (`retriever.py:73-82`), Cross-Encoder neural reranking (`reranker.py:64-102`), claim-level NLI verification (`citation_verifier.py:126-210`), relevance gate at 0.35 (`rag_chain.py:44-70`). Deducted for in-domain near-miss query leakage (H09/H10 in `docs/QA_REPORT.md:185-187`) and superficial 8-chunk sampling in paper comparison (`rag_chain.py:278-280`). |
| **Performance & Scalability** | **6.5 / 10** | Moderate | SQLite WAL mode sustains 50–75 concurrent writes without lock errors (`docs/load_and_resilience_results.json`). Deducted for lack of a distributed task queue (large PDFs block event loops), in-memory rate limiting failure across multi-workers, and embedded ChromaDB single-node bottleneck. |
| **Error Handling & UX** | **8.0 / 10** | Strong | Structured `LLMError` hierarchy (`ai/llm.py`), SSE streaming disconnect handling, toast alerts, responsive Tailwind layouts. Deducted for disconnected AI model selector in `Settings.jsx:40-42`, and PDF provenance modal not being accessible from Chat (`SourceCard.jsx:1-20`). |
| **Deployment & DevOps** | **8.0 / 10** | Strong | Multi-stage Dockerfiles (`backend/Dockerfile`, `frontend/Dockerfile`), NGINX reverse proxy with unbuffered SSE and 300s timeouts (`nginx.conf:24-42`), GitHub Actions CI (`.github/workflows/ci.yml`). Deducted for Docker Desktop host dependency and CI testing on in-memory SQLite masking file concurrency. |
| **Documentation Accuracy** | **7.5 / 10** | Solid | Exceptionally thorough `README.md`, `ARCHITECTURE.md`, `QA_REPORT.md`, and `DEFECT_LOG.md`. Deducted for `API_DOCUMENTATION.md` omitting 15 out of 28 endpoints, `INTERVIEW_PREPARATION.md:69` falsely claiming "Argon2" instead of `bcrypt`, and legacy MongoDB mentions in root `PROJECT_PROGRESS.md`. |
| **Maintainability & Extensibility** | **7.0 / 10** | Solid | Consistent Pydantic models, centralized ORM schemas (`models.py`), clean service layer. Deducted for lack of database migration tooling (Alembic) and relative file storage paths scattering `./uploads` and `./chroma_db`. |
| **OVERALL COMPOSITE SCORE** | **7.4 / 10** | **STRONG PROTOTYPE / PRODUCTION RC** | **Ready for portfolio showcase, technical interviews, and controlled demos; requires infrastructure upgrades for enterprise multi-user production.** |

---

## 3. Part 1: Project History, Evolution & Timeline

### 3.1 Phase Timeline Table

| Phase | Milestone Name | Primary Goal | Key Commits | Files & Features Delivered | Tests Added / Executed | Status | Verification Evidence |
|:---|:---|:---|:---|:---|:---|:---:|:---|
| **Phase 1** | Core Architecture & Initial Ingestion | Establish FastAPI backend, React SPA scaffold, initial vector ingestion, and basic RAG | `f86fa68` (2026-11-01)<br/>`c27e701` (2026-11-04) | Initial repository setup, `backend/app/`, `frontend/src/`, `pypdf` extraction, ChromaDB collections, Docker Compose | 41 unit/regression tests passing (baseline) | **COMPLETE** | Git commit `c27e701`; `PROJECT_PROGRESS.md:20-21` |
| **Phase 2** | Backend Integration & Stabilization | Stabilize API contracts, error handling, and test harness | `988170b` (2026-11-05) | `app/ai/llm.py` error hierarchy, JWT lifespan management, API route sanitization | `test_stage2_stage3_integration.py`, `test_auth_flow.py`, `test_dependencies.py` | **COMPLETE** | Commit `988170b`; `docs/PHASE_2_INTEGRATION_TEST_REPORT.md` |
| **Phase 3** | Frontend Modernization & Accessibility | Build responsive React SPA, SSE streaming, and accessibility | `1ff5661` (2026-11-05) | `frontend/src/pages/`, `ChatMessage.jsx`, `PDFViewerModal.jsx`, Tailwind UI, focus traps | 12 Playwright browser journeys in `frontend/e2e/user_journey.spec.js` | **COMPLETE** | Commit `1ff5661`; `docs/PHASE_3_E2E_TEST_REPORT.md` |
| **Phase 4 & 4.1** | AI Reranking & SQLite Migration | Cross-Encoder neural reranking, SQLite async migration | `021adeb` (2026-11-05)<br/>`a984321` (2026-11-06) | `app/ai/reranker.py`, `app/database/sqlite.py`, `app/database/models.py`, purged MongoDB | `test_reranker.py`, `test_sqlite_schema.py`, `test_retriever_hybrid.py` | **COMPLETE** | Commits `021adeb`, `a984321`; `docs/BENCHMARK_CROSS_ENCODER.md` |
| **Phase 5** | LangGraph Agentic Research | Autonomous multi-agent research workflow with web search | `e520f05` (2026-11-07) | `app/ai/graph.py`, `app/ai/web_search.py`, `app/routes/research.py`, `Research.jsx` | `test_research_graph.py`, `test_task_cancellation.py` (14 tests) | **COMPLETE** | Commit `e520f05`; `docs/PHASE_5_LANGGRAPH_AGENTIC_WORKFLOW.md` |
| **Phase 6** | Citation Verification & Visual Provenance | Atomic claim extraction, NLI scoring, and canvas PDF highlighting | `6ac246b` (2026-11-07) | `app/ai/citation_verifier.py`, `PDFViewerModal.jsx`, textContent bounding boxes | `test_citation_verifier.py`, `test_phase6_citation_provenance.py` | **COMPLETE** | Commit `6ac246b`; `docs/PHASE_6_CITATION_VERIFICATION_AND_VISUAL_PROVENANCE.md` |
| **Phase 7** | Security Hardening & RAG Evaluation | P0 security isolation, rate limiting, and golden evaluation | `1bb875e` (2026-11-07) | `middleware/security.py`, sliding-window rate limiter, `test_rag_evaluation.py` | `test_phase7_security_hardening.py`, `test_rate_limiter_security.py` | **COMPLETE** | Commit `1bb875e`; `docs/PHASE_7_IMPLEMENTATION_REPORT.md` |
| **Phase 8** | Production Readiness & DevOps | Multi-stage Docker, NGINX proxy, non-root user, telemetry | `cabb99d` (2026-11-08)<br/>`0ef3905` (2026-11-08)<br/>`3ddef5e` (2026-11-08) | `docker-compose.yml`, `nginx.conf`, `app/database/models.py` (`UsageTelemetry`), docs | `test_phase8_production_readiness.py`, `test_telemetry.py` | **COMPLETE** | Commits `cabb99d`, `0ef3905`, `3ddef5e`; `docs/FINAL_TEST_REPORT.md` |
| **Post-Release Remediation** | Production Bug Fixing & QA Hardening | Resolve NGINX timeouts/limits, add OCR, relevance gate, and doc sync | `4406c0e` (2026-11-20)<br/>`ed3724b` (2026-11-20)<br/>`da5fbb3` (2026-11-24)<br/>`d752d9c` (2026-11-24)<br/>`3e3c1b4` (2026-11-24) | `frontend/nginx.conf`, `Dockerfile` (Tesseract/Poppler), `rag_chain.py` (0.35 gate), docs sync | `test_ocr_scanned_pdf.py`, `test_resilience_fault_injection.py`, `run_golden_rag_eval.py` | **COMPLETE** | Commits `4406c0e` to `3e3c1b4`; `docs/QA_REPORT.md:1-230` |

---

### 3.2 What Changed Over Time and Why

1. **Migration from MongoDB Atlas to Async SQLite (WAL Mode):**
   - *Why:* Initial Phase 1–3 relied on external MongoDB Atlas (`PROJECT_PROGRESS.md:22-26`). Atlas free tier incurred outbound network latency, external IP allowlist issues, and deployment complexity.
   - *Change:* In Phase 4 (`a984321`), the persistence layer was rewritten using SQLAlchemy 2.0 with `aiosqlite` and Write-Ahead Logging (`PRAGMA journal_mode=WAL;`). This made the application fully self-contained and zero-cost.
2. **Dense Semantic Retrieval to Hybrid Search + Neural Reranking:**
   - *Why:* Naive bi-encoder embeddings (`all-MiniLM-L6-v2`) suffered from the vocabulary mismatch problem, frequently missing exact acronyms, model IDs, and alphanumeric strings (`INTERVIEW_PREPARATION.md:137-148`).
   - *Change:* In Phase 4.1 (`021adeb`), a dual-stage pipeline was implemented: Stage 1 combines dense cosine similarity (70%) with lexical n-gram token overlap (30%); Stage 2 reranks the top-20 candidates using `cross-encoder/ms-marco-MiniLM-L-6-v2` with circuit-breaker protection (`reranker.py:64-102`).
3. **Addition of Native Scanned PDF OCR Fallback:**
   - *Why:* Pure text extraction via `pypdf` silently failed or returned empty strings on scanned image PDFs, causing vector stores to index blank documents (`docs/DEFECT_LOG.md:80-85`, DEF-09).
   - *Change:* In commit `ed3724b`, `pytesseract` and `pdf2image` were introduced, backed by container-level `tesseract-ocr` and `poppler-utils` packages. If extractable text is under 30 characters, the pipeline automatically converts pages to images and runs OCR page-by-page (`services/document_service.py`).
4. **Implementation of Pre-Synthesis RAG Relevance Gate:**
   - *Why:* Out-of-domain queries caused bi-encoders to retrieve distractor chunks, which the LLM would occasionally synthesize into speculative answers (`docs/DEFECT_LOG.md:92-97`, DEF-11).
   - *Change:* In commit `da5fbb3`, `RETRIEVAL_MIN_SCORE: float = 0.35` was added to `settings.py:30`. If the top retrieved candidate's score is below 0.35, the system immediately returns `"I couldn't find this in your documents."` without incurring LLM inference costs (`rag_chain.py:44-70`).
5. **NGINX Upload Limits, Proxy Buffering & Timeouts:**
   - *Why:* NGINX's default `client_max_body_size` (1MB) rejected standard 5–15MB PDFs with HTTP 413, default 60s read timeouts killed deep research jobs, proxy buffering broke real-time SSE streaming, and proxy IP forwarding collapsed all users into one rate-limiting bucket (`docs/DEFECT_LOG.md:14-22`, DEF-04, DEF-08, DEF-10).
   - *Change:* In commit `4406c0e`, `client_max_body_size 25M;`, `proxy_read_timeout 300s;`, `proxy_buffering off;`, and `TRUST_PROXY_HEADERS` were implemented and verified.

---

## 4. Part 2: Feature Inventory & Endpoint Analysis

### 4.1 Core & Extra Features Audit Matrix

| Feature Area | Specification & Scope | Backend Implementation | Frontend Implementation | Automated Tests | Operational Status | Evidence & Deficiencies |
|:---|:---|:---|:---|:---|:---:|:---|
| **1. PDF Upload & Ingestion** | Upload multi-page PDFs up to 20MB, validate magic bytes, chunk text (1000/200), index into ChromaDB | `routes/documents.py:17`<br/>`services/document_service.py:15-85` | `pages/Documents.jsx:45-75`<br/>`components/UploadBox.jsx` | `test_stage4_pdf_processing.py`<br/>`test_document_pipeline.py` | **WORKING** | Ingestion pipeline creates user collections `user_{user_id}`; enforces `%PDF` magic bytes; chunks via `RecursiveCharacterTextSplitter`. |
| **2. Scanned PDF OCR Fallback** | Fallback to PyTesseract OCR when text density is < 30 characters | `services/document_service.py:110-145` | Handled transparently; sets `is_ocr=True` badge | `test_ocr_scanned_pdf.py` (skips cleanly on bare-metal host if binaries missing) | **WORKING** | Verified via synthetic raster PDF fixture in Docker container (`ed3724b`). On Windows bare-metal host, gracefully skips test if Tesseract is uninstalled. |
| **3. Hierarchical Summarization** | Map-reduce summarization producing executive bullets and detailed structured JSON | `routes/documents.py:61`<br/>`ai/rag_chain.py:165-263` | `pages/DocumentDetail.jsx:47-60`<br/>Renders executive bullets & structured cards | `test_summarize_errors.py` (5 unit tests) | **WORKING** | Chunk summaries aggregated into final map-reduce JSON; telemetry recorded in `UsageTelemetry`. |
| **4. Grounded RAG Q&A** | Multi-turn chat conditioned on document context with source attribution | `routes/chat.py:26`<br/>`ai/rag_chain.py:32-160` | `pages/Chat.jsx:100-240`<br/>`components/ChatMessage.jsx` | `test_stage5_stage6_rag_research.py`<br/>`test_rag_evaluation.py` | **WORKING** | Hybrid retrieval fuses dense vector (70%) and lexical overlap (30%); records token telemetry. |
| **5. Real-Time SSE Token Streaming** | Live token delivery via Server-Sent Events with client disconnect resilience | `routes/chat.py:133-380`<br/>Async token generator | `services/chat.js:45-95`<br/>Native `EventSource` / `fetch` reader | `test_document_streaming.py`<br/>`user_journey.spec.js` (E2E) | **WORKING** | Emits `metadata`, `token`, `verification`, and `done` events; handles `request.is_disconnected()`. |
| **6. Multi-Document Comparison** | Cross-document analysis comparing themes, methodologies, and conflicts | `routes/documents.py:99`<br/>`ai/rag_chain.py:265-303` | `pages/Documents.jsx:130-145`<br/>Modal `Multi-Document Comparison` | `test_stage7_api_contract.py` | **PARTIAL** | **Deficiency:** `compare_documents` randomly samples up to 8 chunks from ChromaDB per document (`rag_chain.py:278-280`). For 100-page papers, 8 chunks miss ~95% of document content. |
| **7. Claim-Level Citation Verification** | Decompose answer into atomic sentences, score against context using NLI | `ai/citation_verifier.py:7-210` | `components/ChatMessage.jsx:8-12`<br/>Claim inspection drawer | `test_citation_verifier.py` (4 tests)<br/>`test_phase6_citation_provenance.py` | **WORKING** | Calculates entailment confidence ($\ge 0.65$ supported, $0.40–0.65$ partial); returns verification score. |
| **8. Interactive PDF Text Highlighting** | Dual-pane / modal viewer rendering PDF canvas and overlaying text bounding boxes | `routes/documents.py:43`<br/>Byte-range streaming (`services/document_service.py:258-310`) | `components/PDFViewerModal.jsx:170-250`<br/>`pdfjs-dist` textContent mapping | `citation_provenance.spec.js` (Playwright E2E) | **PARTIAL** | **Deficiency:** Fully operational in `Research.jsx:731-744`, but **not wired into `Chat.jsx`**. Source cards in Chat (`SourceCard.jsx:1-20`) are static pills that do not trigger the PDF viewer modal. |
| **9. Autonomous Research Agent** | Cyclic LangGraph state machine: decompose query, route to docs/web, synthesize | `routes/research.py:18`<br/>`ai/graph.py:24-514`<br/>`services/research_service.py` | `pages/Research.jsx:31-748`<br/>Step timeline, SSE progress, active tasks | `test_research_graph.py` (5 tests)<br/>`test_task_cancellation.py` | **WORKING** | Cyclic StateGraph routes between ChromaDB, Tavily, and DuckDuckGo fallback; supports background execution and cancellation. |
| **10. Multi-Format Report Export** | Export completed research dossiers to PDF, DOCX, and Markdown | `routes/research.py:93`<br/>`services/export_service.py:18-280` | `pages/Research.jsx:87-97`<br/>Export action buttons (PDF, DOCX, MD) | `test_export_service.py` (4 tests) | **WORKING** | Produces formatted binary attachments via ReportLab (PDF), python-docx (DOCX), and UTF-8 Markdown. |
| **11. Conversation History & Sessions** | Create, list, rename, delete chat threads and persist messages | `routes/chat.py:385-445` | `pages/Chat.jsx:31-60`<br/>Sidebar conversation list, inline renaming | `test_stage7_api_contract.py` | **WORKING** | Relational `conversations` and `messages` tables stored in SQLite; supports cascade deletion. |
| **12. Workspace Analytics Dashboard** | Real-time counts of documents, research sessions, messages, and threads | `routes/documents.py:31`<br/>`services/document_service.py:238-256` | `pages/Dashboard.jsx:21-120`<br/>Metric cards, recent uploads table | `test_stage7_api_contract.py` | **WORKING** | Aggregates counts across SQLite tables via async `select(func.count(...))`. |
| **13. User Settings & Account Management** | Update profile name, change password, delete account, AI model selector | `routes/auth.py:27-37`<br/>`services/auth_service.py` | `pages/Settings.jsx:20-324` | `test_auth_service.py` | **PARTIAL** | Profile updates, password changes, and account deletion work. **Deficiency:** AI Model and Temperature settings (`Settings.jsx:40-42, 255-283`) are purely in React component state with no save button, no localStorage persistence, and no backend API. |

---

### 4.2 Comprehensive API Endpoint Inventory (28 Endpoints)

| Method & Route | Module | Documented in `API_DOCUMENTATION.md`? | Automated Tests Covering Route | Operational Status | Notes / Discrepancies |
|:---|:---|:---:|:---|:---:|:---|
| `GET /health` | `main.py:48` | **YES** (Section 1) | `test_main_lifespan.py`, `test_resilience_fault_injection.py` | WORKING | Returns system status and SQLite connection health. |
| `POST /api/auth/register` | `routes/auth.py:11` | **YES** (Section 2) | `test_auth_flow.py`, `test_auth_service.py`, `user_journey.spec.js` | WORKING | Creates user, normalizes email, hashes with bcrypt. |
| `POST /api/auth/login` | `routes/auth.py:15` | **YES** (Section 2) | `test_auth_flow.py`, `test_auth_service.py`, `user_journey.spec.js` | WORKING | Validates credentials, issues 24-hour Bearer JWT. |
| `GET /api/auth/me` | `routes/auth.py:19` | **YES** (Section 2) | `test_dependencies.py`, `user_journey.spec.js` | WORKING | Injects user from Bearer JWT payload. |
| `POST /api/auth/logout` | `routes/auth.py:23` | ❌ **NO** | `test_auth_service.py` | **PARTIAL** | **Stateless stub:** returns `{"message": "Logged out"}` without server-side token invalidation. |
| `PUT /api/auth/profile` | `routes/auth.py:27` | ❌ **NO** | `test_auth_service.py` | WORKING | Updates user full name. |
| `PUT /api/auth/change-password` | `routes/auth.py:31` | ❌ **NO** | `test_auth_service.py` | WORKING | Validates old password, applies bcrypt hash to new password. |
| `DELETE /api/auth/account` | `routes/auth.py:35` | ❌ **NO** | `test_auth_service.py` | WORKING | Cascades deletion across SQLite records, uploads, and ChromaDB. |
| `POST /api/documents/upload` | `routes/documents.py:17` | **YES** (Section 3) | `test_stage4_pdf_processing.py`, `test_document_pipeline.py` | WORKING | Accepts PDF $\le 20\text{MB}$, verifies magic bytes, chunks and embeds. |
| `GET /api/documents/` | `routes/documents.py:22` | **YES** (Section 3) | `test_stage4_pdf_processing.py`, `test_stage7_api_contract.py` | WORKING | Lists user documents with optional filename search. |
| `GET /api/documents/stats` | `routes/documents.py:31` | ❌ **NO** | `test_stage7_api_contract.py` | WORKING | Returns dashboard metrics for authenticated user. |
| `GET /api/documents/{document_id}` | `routes/documents.py:37` | **YES** (Section 3) | `test_stage7_api_contract.py`, `test_stage4_pdf_processing.py` | WORKING | Fetches document record with status and summary. |
| `GET /api/documents/{document_id}/file` | `routes/documents.py:43` | ❌ **NO** | `test_document_streaming.py` | WORKING | Streams binary PDF with RFC 7233 byte-range support. |
| `DELETE /api/documents/{document_id}` | `routes/documents.py:54` | ❌ **NO** | `test_retriever_cleanup.py`, `test_stage4_pdf_processing.py` | WORKING | Deletes DB record, disk file, and ChromaDB embeddings. |
| `POST /api/documents/{document_id}/summarize` | `routes/documents.py:61` | **YES** (Section 3) | `test_summarize_errors.py` | WORKING | Triggers map-reduce summarization with token tracking. |
| `POST /api/documents/compare` | `routes/documents.py:99` | ❌ **NO** | `test_stage7_api_contract.py` | **PARTIAL** | Compares documents, but samples only 8 chunks per document. |
| `POST /api/chat/` | `routes/chat.py:26` | **YES** (Section 4) | `test_stage5_stage6_rag_research.py`, `test_rag_evaluation.py` | WORKING | Standard JSON RAG query with citation verification. |
| `POST /api/chat/stream` | `routes/chat.py:133` | **YES** (Section 4) | `test_document_streaming.py`, `user_journey.spec.js` | WORKING | Real-time SSE token stream with verification metadata. |
| `GET /api/chat/conversations` | `routes/chat.py:385` | ❌ **NO** | `test_stage7_api_contract.py` | WORKING | Lists conversation threads for current user. |
| `GET /api/chat/conversations/{id}` | `routes/chat.py:396` | ❌ **NO** | `test_stage7_api_contract.py` | WORKING | Retrieves thread messages, sources, and verification records. |
| `PUT /api/chat/conversations/{id}` | `routes/chat.py:416` | ❌ **NO** | `test_stage7_api_contract.py` | WORKING | Renames conversation title. |
| `DELETE /api/chat/conversations/{id}` | `routes/chat.py:431` | ❌ **NO** | `test_stage7_api_contract.py` | WORKING | Deletes conversation thread and associated messages. |
| `POST /api/research/` | `routes/research.py:18` | **YES** (Section 5) | `test_research_graph.py` | WORKING | Dispatches LangGraph state machine workflow. |
| `GET /api/research/` | `routes/research.py:29` | ❌ **NO** | `test_stage7_api_contract.py` | WORKING | Lists all research dossiers for current user. |
| `GET /api/research/{research_id}` | `routes/research.py:35` | ❌ **NO** | `test_stage7_api_contract.py` | WORKING | Fetches single research task status and synthesis. |
| `POST /api/research/{research_id}/cancel` | `routes/research.py:41` | ❌ **NO** | `test_task_cancellation.py` | WORKING | Sets task status to cancelled and cancels background task. |
| `GET /api/research/{research_id}/events` | `routes/research.py:51` | **YES** (Section 5) | `test_document_streaming.py` | WORKING | SSE stream emitting step-by-step agent progress. |
| `GET /api/research/{research_id}/export` | `routes/research.py:93` | **YES** (Section 5) | `test_export_service.py` | WORKING | Generates downloadable report in PDF, DOCX, or Markdown. |

> [!WARNING]
> **API Documentation Gap:** Out of **28 implemented REST endpoints**, only **13 endpoints (46.4%)** are documented in `API_DOCUMENTATION.md`. **15 endpoints (53.6%)** are omitted from written docs, though exposed via FastAPI's auto-generated Swagger UI (`/docs`).

---

### 4.3 Frontend Page Inventory (9 Pages)

| Page Component | Route Path | Primary Purpose | Documented? | Tested in E2E? | Status | Observations |
|:---|:---|:---|:---:|:---:|:---:|:---|
| `Landing.jsx` | `/` | Product overview, feature showcases, call-to-action buttons | YES | YES (`user_journey.spec.js`) | WORKING | Clean modern landing page. |
| `Login.jsx` | `/login` | User authentication via email & password | YES | YES (`user_journey.spec.js`) | WORKING | Enforces validation, handles 401/429 errors cleanly. |
| `Signup.jsx` | `/signup` | User account registration | YES | YES (`user_journey.spec.js`) | WORKING | Enforces 8+ char password, redirects to `/dashboard`. |
| `Dashboard.jsx` | `/dashboard` | Workspace metrics overview and recent activity | YES | YES (`user_journey.spec.js`) | WORKING | Fetches `/api/documents/stats`, lists recent documents & research. |
| `Documents.jsx` | `/documents` | Document upload, listing, filtering, multi-select comparison | YES | YES (`user_journey.spec.js`) | WORKING | Upload box with drag-and-drop; multi-doc compare modal. |
| `DocumentDetail.jsx` | `/documents/:id` | Document metadata inspection and map-reduce summarization | YES | YES (`user_journey.spec.js`) | WORKING | Shows executive bullets; **lacks an inline PDF viewer button**. |
| `Chat.jsx` | `/chat` | Multi-turn RAG chat, document filtering pills, voice dictation | YES | YES (`user_journey.spec.js`) | WORKING | SSE streaming; **citations lack click-through to PDFViewerModal**. |
| `Research.jsx` | `/research` | LangGraph multi-step research agent, SSE progress, exports | YES | YES (`citation_provenance.spec.js`)| WORKING | Features visual PDF provenance modal with text bounding boxes. |
| `Settings.jsx` | `/settings` | Profile, password changes, account wipe, model settings | YES | ❌ Untested in E2E | **PARTIAL** | Profile and password work; **AI model settings are cosmetic**. |

---

## 5. Part 3: Deep Technical Quality & Readiness Review

### 5.1 Architecture & Code Quality (Score: 7.5 / 10)
- **Strengths:**
  - Modern asynchronous architecture utilizing FastAPI, Pydantic v2 settings, and SQLAlchemy 2.0 with `aiosqlite`.
  - Clean separation of concerns across route handlers (`routes/`), business domain services (`services/`), database persistence (`database/`), and AI chains (`ai/`).
  - Graceful application lifespan management (`main.py:16-36`) that initializes SQLite PRAGMAs, creates tables idempotently, pre-warms the neural reranker in a worker thread, and shuts down cleanly.
- **Weaknesses:**
  - **Relative Path Fragmentation (Root Cause of Directory Duplication):** In `backend/app/config/settings.py:8-18`, storage paths are configured with relative strings: `DATA_DIRECTORY = "./data"`, `CHROMA_PERSIST_DIRECTORY = "./chroma_db"`, `UPLOAD_DIRECTORY = "./uploads"`. Because relative paths resolve against the process's current working directory (`os.getcwd()`), executing commands from different locations has created **three duplicate instances** of `chroma_db` and `uploads`:
    1. Workspace root: `c:\Users\sri20\Downloads\ai-research-document-agent-main\chroma_db`
    2. Repository root: `...\ai-research-document-agent-main\ai-research-document-agent-main\chroma_db`
    3. Backend directory: `...\ai-research-document-agent-main\backend\chroma_db`
    *Remedy:* Resolve all storage paths relative to the application package root: `Path(__file__).resolve().parent.parent.parent / "data"`.

### 5.2 Security & Multi-Tenancy (Score: 8.0 / 10)
- **Strengths:**
  - **P0 Tenant Isolation:** All database queries and vector searches enforce `user_id` scoping. Verified via automated IDOR attack simulations (`docs/full_qa_suite_output.json:3-84`), confirming that cross-tenant reads, deletes, file streams, and research exports return HTTP 403 Forbidden or HTTP 404 Not Found.
  - **Magic-Byte PDF Validation:** Uploads enforce `%PDF-` binary magic-byte signatures (`app/services/document_service.py`), safely rejecting renamed executables or scripts.
  - **Structural Prompt Injection Hardening:** Injected prompts in PDFs are contained within XML structural boundaries (`<untrusted_document_context>`), preventing prompt hijacking.
  - **Container Hardening:** Backend container executes as an unprivileged application user (`appuser`, UID 10001) in `backend/Dockerfile:26`.
- **Weaknesses:**
  - **Stateless No-Op Logout:** `POST /api/auth/logout` (`routes/auth.py:23-25`) simply returns `{"message": "Logged out"}` without blacklisting or invalidating the JWT. If a token is compromised, it remains valid until its 24-hour expiration.
  - **Absence of Refresh Tokens:** Authentication uses a single long-lived access token (`JWT_EXPIRATION_HOURS = 24`). Standard enterprise security mandates short-lived access tokens (15–30 minutes) combined with secure, rotating refresh tokens.
  - **In-Memory Rate Limiting Limitation:** The sliding-window rate limiter stores request timestamps in Python process memory (`middleware/security.py`). If the application runs with multiple Uvicorn workers (`SERVER_WORKERS > 1`), rate limit buckets are not synchronized across workers.

### 5.3 Test Coverage & Quality (Score: 7.5 / 10)
- **Strengths:**
  - **166 passing backend tests** in 60.46s (100% active test pass rate) across 30 dedicated test modules.
  - **70% overall statement and branch coverage** across 2,685 statements in `backend/app` (`docs/QA_REPORT.md:63-94`).
  - High coverage on core business logic: `export_service.py` (100%), `embeddings.py` (100%), `dependencies.py` (100%), `settings.py` (96%), `citation_verifier.py` (90%), `reranker.py` (88%), `graph.py` (83%), `document_service.py` (81%).
  - Dedicated resilience and fault injection suite (`test_resilience_fault_injection.py`) testing 7 failure scenarios (ChromaDB lock, read-only DB, LLM gateway timeout, 502 Bad Gateway, Tavily outage with DuckDuckGo fallback).
  - 12 Playwright browser journeys verifying full-stack user flows.
- **Weaknesses:**
  - Low direct unit coverage on `routes/chat.py` (10%) and `ai/web_search.py` (12%). Real-time streaming loops are validated via E2E rather than isolated unit tests; external web search is mocked offline.
  - Frontend lacks a standalone `npm run test` or `eslint` CI script (`package.json`), relying solely on Vite production build compilation checks.

### 5.4 AI & RAG Subsystem Quality (Score: 7.0 / 10)
- **Strengths:**
  - **Calibrated Hybrid Retrieval:** Blends 70% dense cosine similarity (`all-MiniLM-L6-v2`) with 30% lexical n-gram token overlap, eliminating single-retriever blind spots (`retriever.py:73-82`).
  - **Neural Cross-Encoder Reranking:** Computes all-to-all cross-attention on candidate pairs (`ms-marco-MiniLM-L-6-v2`) with circuit-breaker fallback to bi-encoder scores.
  - **Claim-Level Citation Verification:** Decomposes answers into atomic claims, tests entailment via NLI (`citation_verifier.py`), and calculates groundedness confidence scores.
  - **Empirical Evaluation Evidence:** Hit Rate @ k=3 and k=5 achieved 100.0% on both the 32-case tuning set and 10-case held-out set (`docs/QA_REPORT.md:163-172`).
- **Weaknesses:**
  - **Refusal Gate Limits on In-Domain Near-Misses:** While the scalar relevance threshold (`RETRIEVAL_MIN_SCORE = 0.35`) cleanly rejects completely out-of-domain queries (e.g., polymer synthesis: score 0.1440), in-domain near-miss queries share domain vocabulary and score ~0.65–0.67, bypassing the pre-retrieval gate (`docs/QA_REPORT.md:185-187`, H09, H10).
  - **Document Comparison Sampling Blind Spot:** In `ai/rag_chain.py:278-280`, document comparison samples only up to 8 chunks per document. For substantial technical papers, this samples less than 5% of the text, risking omission of critical comparative findings.
  - **External LLM Quota Gating:** Baseline live verification on OpenRouter encountered HTTP 429 quota exhaustion (`README.md:39`). Generative synthesis requires user-supplied API keys or a local Ollama server.

### 5.5 Performance & Scalability (Score: 6.5 / 10)
- **Strengths:**
  - SQLite Write-Ahead Logging (WAL) and `busy_timeout = 5000ms` sustained 100 concurrent uploads writing binary files and committing metadata with **0 database lock errors** (`docs/load_and_resilience_results.json:50-100`).
  - Text indexing latency is fast for standard documents: single-page memorandum in 5.2ms, 10 pages in 31.4ms, 100 pages in 307.4ms (`docs/QA_REPORT.md:131-139`).
- **Weaknesses:**
  - **SQLite Single-Writer Ceiling:** Under sustained 100 concurrent upload requests, p95 write latency rose to 2.14 seconds. SQLite's database-level write lock creates an empirical ceiling of ~50–75 concurrent write operations.
  - **No Distributed Job Queue:** PDF text extraction, OCR, embedding generation, and LangGraph research tasks execute either inside FastAPI request lifecycles or via in-process `BackgroundTasks`. A CPU-heavy OCR task or deep research job monopolizes application worker threads.
  - **Embedded Vector Store Bottleneck:** ChromaDB runs in embedded SQLite/HNSW mode sharing the host disk volume, limiting horizontal scaling across multiple container instances.

### 5.6 Error Handling & User Experience (Score: 8.0 / 10)
- **Strengths:**
  - Standardized `LLMError` hierarchy cleanly maps external provider failures (401, 429, 502, 504) to HTTP 502 Bad Gateway with human-readable error messages.
  - SSE streaming detects client disconnections (`request.is_disconnected()`), preventing runaway LLM generation loops.
  - Frontend features polished visual polish: loading skeletons, animated typing feedback, confirm modals for destructive actions, and responsive layout.
- **Weaknesses:**
  - **Placebo AI Settings:** In `frontend/src/pages/Settings.jsx:40-42, 255-283`, the "AI Model Settings" dropdown and temperature slider have no persistence logic or API binding.
  - **Chat Citation Disconnect:** Citation badges in `ChatMessage.jsx` do not launch the interactive `PDFViewerModal`. Visual text provenance is only reachable via the `Research.jsx` interface.

### 5.7 Deployment & DevOps (Score: 8.0 / 10)
- **Strengths:**
  - Multi-container Docker Compose architecture (`backend` + `frontend` via NGINX).
  - Containers execute as an unprivileged user (`appuser`, UID 10001).
  - NGINX configured with `client_max_body_size 25M;`, `proxy_read_timeout 300s;`, and unbuffered SSE paths.
  - CI pipeline (`.github/workflows/ci.yml`) runs Pytest with in-memory SQLite, frontend Vite build, and Playwright E2E suites on every push.
- **Weaknesses:**
  - On developer workstations without Docker Desktop active, compose orchestration cannot initialize (`DEFECT_LOG.md:25`, DEF-14).
  - CI tests execute against `sqlite+aiosqlite:///:memory:`, which utilizes `StaticPool` and does not test filesystem concurrency or WAL write locking.

### 5.8 Documentation Accuracy & Hygiene (Score: 7.5 / 10)
- **Strengths:**
  - Exceptionally thorough documentation across `README.md`, `ARCHITECTURE.md`, `SETUP_GUIDE.md`, `QA_REPORT.md`, and `DEFECT_LOG.md`.
  - All 15 known bugs logged with root causes, commit hashes, and verification evidence.
- **Discrepancies & Contradictions Identified:**
  1. **Argon2 Contradiction:** `docs/INTERVIEW_PREPARATION.md:69` claims: *"JWT authentication with Argon2"*. Code inspection of `backend/app/utils/security.py:2-10` and `requirements.txt:6` confirms the system strictly uses **`bcrypt`**.
  2. **API Documentation Gap:** `API_DOCUMENTATION.md` covers only 13 endpoints; 15 endpoints are omitted.
  3. **Stale Progress Document:** The root `PROJECT_PROGRESS.md` (dated 2026-11-02) still references MongoDB Atlas and 41 tests from an earlier phase, conflicting with the current SQLite architecture and 166-test suite.
  4. **Write-Only Usage Telemetry:** `UsageTelemetry` model is actively populated during chat, summaries, and research (`models.py:225-261`), but no API endpoint or UI dashboard reads from this table.

---

## 6. Part 4: Gaps, Feature Comparison & Strategic Roadmap

### 6.1 Industry Standard Research Product Comparison Matrix

| Capability / Feature Area | Why It Matters for a Research Assistant | Effort | Priority | Project Current Status | Evidence / Analysis |
|:---|:---|:---:|:---:|:---:|:---|
| **Hybrid Retrieval + Reranking** | Solves keyword blindness on technical terms and patent IDs | M | MUST | **BUILT** | Fuses 70% dense + 30% lexical; reranked via Cross-Encoder (`retriever.py`, `reranker.py`). |
| **Claim-Level Citation Verification** | Eliminates hallucination; verifies claims against source text | L | MUST | **BUILT** | Atomic claim splitting, NLI scoring, veracity score (`citation_verifier.py`). |
| **Visual PDF Provenance** | User can audit exact text bounding boxes on original PDF pages | M | MUST | **BUILT (PARTIAL)** | Implemented in `PDFViewerModal.jsx` and `Research.jsx`; **missing in `Chat.jsx`**. |
| **Multi-Format Dossier Export** | Researchers require exportable artifacts for papers and notes | M | SHOULD | **BUILT** | Exports to PDF (ReportLab), DOCX (`python-docx`), and Markdown (`export_service.py`). |
| **Multi-Agent Web/Doc Research** | Automates multi-hop research requiring external and internal data | L | SHOULD | **BUILT** | LangGraph cyclic StateGraph with query decomposition and web search (`graph.py`). |
| **Scanned PDF OCR Fallback** | Extracts text from scanned PDFs, archives, and printed papers | M | MUST | **BUILT** | Automatic fallback via PyTesseract and Poppler (`services/document_service.py`). |
| **PostgreSQL Migration Path** | SQLite single-writer lock limits concurrent enterprise users | L | MUST | **MISSING** | Code is tied to SQLite WAL; requires PostgreSQL + asyncpg for high-concurrency production. |
| **Background Job Queue (Celery/Redis)**| Long PDF extraction and deep research tie up application threads | M | MUST | **MISSING** | Currently uses FastAPI in-process `BackgroundTasks` (`routes/research.py:23`). |
| **Refresh Tokens & Revocation** | Stateless 24h JWT cannot be revoked on logout or credential leak | M | MUST | **MISSING** | `logout` route is a no-op stub; no token blacklist, revocation list, or refresh rotation. |
| **Password Reset & Email Verification** | Critical for user onboarding and self-service account recovery | M | SHOULD | **MISSING** | No SMTP integration, tokenized email verification, or forgot-password flows exist. |
| **Global Multi-Document Search** | Search across all user documents simultaneously from one bar | S | SHOULD | **MISSING** | `GET /api/documents/?search=` only filters filename strings; no global cross-doc semantic query bar. |
| **Multi-Document Chat** | Interrogate a cluster of 5–10 papers simultaneously in chat | S | SHOULD | **BUILT** | `ChatRequest.document_ids` accepts list of IDs; UI allows multi-pill selection (`Chat.jsx`). |
| **Functional Model & Temp Selector** | Users need to switch between fast models (Haiku) and reasoning models | S | MUST | **MISSING (PLACEBO)** | Settings page has dropdown and slider, but it is unpersisted and ignored by backend. |
| **Citation Export (BibTeX, RIS)** | Researchers need copy-paste BibTeX entries for LaTeX drafting | S | SHOULD | **MISSING** | Exports support PDF/DOCX/MD, but lack `.bib` BibTeX or RIS citation format. |
| **Usage Limits & Cost Display** | Prevents unexpected API credit exhaustion and displays cost | S | SHOULD | **MISSING (INTERNAL)**| Token costs are tracked in `UsageTelemetry` table, but never displayed in UI. |
| **Admin & Monitoring Dashboard** | Observability into system throughput, active queues, and errors | M | SHOULD | **MISSING** | `/health` endpoint exists; no admin panel or Grafana/Prometheus metric exporter. |
| **Retry & Resume for Failed Ingestion** | Network blips or corrupted pages should not require re-uploading | S | SHOULD | **MISSING** | Document failure marks status as `failed`; no resume or retry endpoint exists. |
| **Document Folders & Tagging** | Organize large libraries by project, literature review, or topic | S | NICE | **MISSING** | Flat document list only; no folders, tags, or collections. |
| **Saved Prompts & Prompt Templates** | Fast execution of recurring research prompts | S | NICE | **MISSING** | No prompt library or pinned prompt shortcuts in Chat. |
| **Shareable Public Reports** | Share a read-only link of a completed research dossier | M | NICE | **MISSING** | Dossiers are strictly isolated to the owning user; no public tokenized sharing. |
| **Dark Mode Theme** | Standard developer and researcher accessibility expectation | S | NICE | **MISSING** | UI uses clean light-mode Tailwind classes (`bg-slate-50`); no dark mode toggle. |
| **Automated Backups & Disaster Recovery** | Protects SQLite files and ChromaDB indices against host failure | M | MUST | **MISSING** | Data resides in Docker volumes; no scheduled S3 snapshot or backup script. |

---

### 6.2 Ranked Strategic Roadmap: Top 5 Next Engineering Priorities

#### Priority 1: Connect PDF Provenance Modal to Chat & Fix Settings Model Selector
- **Objective:** Eliminate UX dead-ends by enabling click-to-highlight in Chat and making AI model selection functional.
- **Implementation Plan:**
  1. Update `frontend/src/components/SourceCard.jsx` to accept an `onClick` callback and display an interactive visual indicator.
  2. Wire `PDFViewerModal` into `frontend/src/pages/Chat.jsx`, opening the modal on source card click with target page and passage text.
  3. Update `backend/app/schemas/chat.py` to accept optional `model: Optional[str]` and `temperature: Optional[float]`.
  4. In `frontend/src/pages/Settings.jsx`, persist model preferences to `localStorage` or add a `user_preferences` table in SQLite with a `PUT /api/auth/preferences` route.
- **Files Affected:** `frontend/src/components/SourceCard.jsx`, `frontend/src/pages/Chat.jsx`, `frontend/src/pages/Settings.jsx`, `backend/app/schemas/chat.py`, `backend/app/routes/chat.py`.
- **Testing:** Playwright E2E spec verifying that clicking a citation in chat opens the PDF viewer modal and renders bounding box highlights.

#### Priority 2: Asynchronous Background Job Queue (Celery / Redis)
- **Objective:** Decouple PDF extraction, OCR, vector embedding, and LangGraph execution from FastAPI application worker threads.
- **Implementation Plan:**
  1. Introduce Redis as a message broker and result backend in `docker-compose.yml`.
  2. Implement Celery or ARQ task workers in `backend/app/workers/`.
  3. Refactor `upload_document` and `start_research` routes to dispatch task IDs immediately with HTTP 202 Accepted.
  4. Add client polling or SSE event dispatching on task status.
- **Files Affected:** `docker-compose.yml`, `backend/requirements.txt`, `backend/app/workers/tasks.py`, `backend/app/routes/documents.py`, `backend/app/routes/research.py`.
- **Testing:** Integration tests asserting that uploads of 100-page PDFs return 202 Accepted in $<100\text{ms}$ while worker logs show asynchronous chunking and indexing.

#### Priority 3: Production PostgreSQL & Distributed Vector Store Migration Path
- **Objective:** Remove the SQLite single-writer write-contention ceiling and embedded ChromaDB single-node bottleneck.
- **Implementation Plan:**
  1. Configure SQLAlchemy database URL to support PostgreSQL via `asyncpg` (`postgresql+asyncpg://...`).
  2. Introduce Alembic for version-controlled database schema migrations (`backend/alembic/`).
  3. Transition ChromaDB from local embedded mode (`./chroma_db`) to a standalone Chroma server container or pgvector extension.
- **Files Affected:** `backend/requirements.txt`, `backend/app/config/settings.py`, `backend/app/database/sqlite.py` (rename to `database.py`), `docker-compose.yml`.
- **Testing:** Concurrency load test executing 200 concurrent writes with 0 lock errors and p95 latency $<300\text{ms}$.

#### Priority 4: Enterprise Authentication Hardening (Refresh Tokens & Revocation)
- **Objective:** Eliminate security risks of 24-hour unrevocable JWTs and implement proper logout.
- **Implementation Plan:**
  1. Reduce access token lifetime to 15 minutes (`JWT_ACCESS_EXPIRATION_MINUTES = 15`).
  2. Issue HTTP-only, secure refresh tokens stored in a Redis or database `refresh_tokens` table.
  3. Implement `POST /api/auth/refresh` endpoint to exchange valid refresh tokens for new access tokens.
  4. Update `POST /api/auth/logout` to revoke the refresh token and add the access token JTI to a Redis blocklist until expiration.
- **Files Affected:** `backend/app/utils/security.py`, `backend/app/routes/auth.py`, `backend/app/services/auth_service.py`, `frontend/src/services/api.js`.
- **Testing:** Pytest verifying that after calling `/api/auth/logout`, former access tokens return HTTP 401 Unauthorized.

#### Priority 5: BibTeX Citation Export & True Full-Document Comparison
- **Objective:** Enhance researcher utility by adding BibTeX citation downloads and upgrading paper comparison from 8-chunk sampling to map-reduce comparative synthesis.
- **Implementation Plan:**
  1. Add `GET /api/documents/{id}/citation?format=bibtex` returning formatted BibTeX entries extracted from PDF metadata / DOI.
  2. Refactor `compare_documents` in `backend/app/ai/rag_chain.py` to execute a map-reduce comparison: summarize each paper along standard dimensions (problem, methodology, findings, limitations) before executing the final comparative prompt, rather than sampling 8 random chunks.
- **Files Affected:** `backend/app/routes/documents.py`, `backend/app/ai/rag_chain.py`, `frontend/src/pages/Documents.jsx`, `frontend/src/services/documents.js`.
- **Testing:** Unit test comparing two 50-page documents and validating that the comparative synthesis encompasses all major sections.

---

## 7. Part 5: Is the Project Complete? — Formal Verdicts

### Verdict 1: Complete as a College / Portfolio Project?
**Verdict:** **YES**
- **Justification:**
  - ResearchIQ significantly exceeds the requirements of a college capstone or graduate-level portfolio project.
  - It demonstrates mastery across the modern AI stack: local sentence transformers, hybrid retrieval, cross-encoder reranking, LangGraph multi-agent orchestration, and canvas-level visual PDF provenance.
  - It boasts 166 passing backend tests, 12 Playwright E2E browser journeys, multi-stage Docker containerization with non-root security, and an NGINX reverse proxy.
  - The architectural documentation (`ARCHITECTURE.md`, `INTERVIEW_PREPARATION.md`, `QA_REPORT.md`) is of exceptional engineering quality.

---

### Verdict 2: Ready for a Public Demo?
**Verdict:** **YES (CONDITIONAL)**
- **Conditions & Prerequisites:**
  1. **Working Working Directory:** The backend server and frontend build must be launched from the inner repository root (`ai-research-document-agent-main/ai-research-document-agent-main`) to avoid path fragmentation into duplicate `chroma_db` folders.
  2. **Active LLM Provider Credits:** A valid OpenRouter API key with available balance (or a locally running Ollama instance) must be configured in `backend/.env`.
  3. **Demo Script Discipline:** The presenter must demonstrate the visual PDF provenance feature through the **Research** interface (`/research`), avoiding clicking citations in Chat where the modal is currently unlinked.

---

### Verdict 3: Ready for Real Users in Production?
**Verdict:** **NO**
- **Specific Production Blockers:**
  1. **SQLite Single-Writer Ceiling:** Sustained concurrent uploads degrade latency and risk write queue exhaustion at scale.
  2. **No Background Worker Queue:** PDF extraction, PyTesseract OCR, and LangGraph research tasks execute on FastAPI event loop threads, creating resource starvation during multi-user traffic.
  3. **Process-Isolated Rate Limiter:** The in-memory rate limiter does not synchronize across multi-worker deployments (`settings.SERVER_WORKERS > 1`), allowing users to bypass quotas or causing false 429s.
  4. **Stateless Unrevocable JWTs:** 24-hour tokens cannot be invalidated upon logout; no refresh token rotation or password reset flows exist.
  5. **Lack of Database Migrations:** Schema changes in `models.py` require table dropping or manual SQL scripts; no Alembic migration pipeline is established.
  6. **Placebo Model Settings:** Settings page LLM dropdown is disconnected from backend execution.

---

### Verdict 4: Ready to Show in a Job Interview?
**Verdict:** **YES**
- **Justification:** Demonstrates deep end-to-end engineering rigor, full-stack competence, and transparency regarding operational trade-offs.

#### The 5 Toughest Interview Questions & Honest Senior Answers:

##### Question 1: *"Your documentation in `INTERVIEW_PREPARATION.md:69` claims 'JWT authentication with Argon2', but the code uses bcrypt. Why the discrepancy, and how does your password security actually work?"*
> **Candidate Answer:**  
> *"That was an accurate catch of documentation drift that occurred during a rapid prototyping iteration. The system actually implements standard `bcrypt` via the Python `bcrypt` library (`backend/app/utils/security.py:7-18`). Because bcrypt has an inherent 72-byte input limitation, our implementation explicitly truncates UTF-8 encoded bytes to 72 characters (`password.encode('utf-8')[:72]`) prior to hashing with a cryptographically secure salt (`bcrypt.gensalt()`). If migrating to Argon2id in the future, we would utilize `argon2-cffi` to provide better memory-hardness against GPU/ASIC brute-force cracking without the 72-byte restriction."*

##### Question 2: *"Why did you tune the RAG relevance refusal threshold (0.35) on the golden test set, and how does it perform on genuine held-out data?"*
> **Candidate Answer:**  
> *"We initially calibrated `RETRIEVAL_MIN_SCORE = 0.35` on our 32-case golden tuning set to eliminate speculative hallucinations on out-of-domain questions. However, to evaluate true out-of-sample generalization, we conducted a held-out evaluation on 10 unseen queries (`docs/QA_REPORT.md:163-187`). While out-of-domain queries like polymer synthesis (score 0.1440) were cleanly caught and refused, we discovered that dense bi-encoders map in-domain near-miss queries to adjacent vector clusters (scores ~0.65–0.67), bypassing the scalar threshold. We document this honestly: scalar thresholds alone cannot filter in-domain near-misses; they must be caught by LLM prompt refusal instructions and validated by post-generation citation veracity checking."*

##### Question 3: *"Why did you use SQLite WAL mode instead of PostgreSQL, and what are its exact concurrency failure modes?"*
> **Candidate Answer:**  
> *"SQLite in WAL mode (`PRAGMA journal_mode=WAL;`) with a 30-second busy timeout was selected to keep ResearchIQ 100% self-contained, zero-dependency, and cost-free for local deployment. In WAL mode, readers never block writers, and writers never block readers. In our load benchmarks (`docs/load_and_resilience_results.json`), SQLite sustained 100 concurrent writes without a single `database is locked` error. However, SQLite permits only one writer at any given instant. Under 100 concurrent uploads, write serialization increased p95 latency to 2.14 seconds. For an enterprise SaaS with over 50 concurrent writing users, migrating to PostgreSQL with connection pooling via `pgbouncer` is the required path."*

##### Question 4: *"In `Settings.jsx`, the user can select an LLM model and adjust temperature, but these values are never sent to the backend. Why is this disconnected?"*
> **Candidate Answer:**  
> *"The frontend UI in `Settings.jsx:40-42` was scaffolded ahead of the backend multi-tenant preference API. Currently, the backend model is globally controlled via `LLM_MODEL` in `settings.py:15` (`openai/gpt-4o-mini`). While the UI component renders cleanly, it is currently client-side state only. Our top roadmap item is to implement a `user_preferences` table in the database and accept `model` and `temperature` overrides in `ChatRequest` and `ResearchRequest` so individual users can choose between fast models like Claude 3.5 Haiku and reasoning models."*

##### Question 5: *"During your baseline test run, your OpenRouter API call returned HTTP 429. How does your system handle upstream LLM outages or rate limits?"*
> **Candidate Answer:**  
> *"When OpenRouter returned HTTP 429 due to credit exhaustion on the free tier, our error handling pipeline caught the upstream exception in `ai/llm.py` and mapped it to a structured `LLMError` with HTTP 502 Bad Gateway and a descriptive message. Our test suite runs 100% offline using deterministic mocks, synthetic fixtures, and local `all-MiniLM-L6-v2` embeddings, ensuring tests pass without network dependencies. To prevent downtime in production, we have architected the system to support zero-code local inference fallback via Ollama or vLLM by simply updating `LLM_BASE_URL` in `.env`."*

---

## 8. Part 6: Unverified Claims & Disclaimers

The following items could not be independently proved from local source code and static artifacts, or represent known discrepancies:
1. **UNVERIFIED: Argon2 Password Hashing:** Contradicted by codebase reality. `INTERVIEW_PREPARATION.md:69` claims Argon2; codebase uses `bcrypt` (`backend/app/utils/security.py:2-10`).
2. **UNVERIFIED: Live External OpenRouter Synthesis during Baseline Audit:** Unverified due to upstream `HTTP 429` (credit quota exhausted) during the initial testing pass (`README.md:39`). System architecture, prompt construction, and citation verification are verified via offline fixtures and unit tests.
3. **UNVERIFIED: Bare-Metal Host Scanned PDF OCR:** `test_ocr_scanned_pdf.py` passed in Docker where `tesseract-ocr` and `poppler-utils` are installed, but skips cleanly on developer bare-metal hosts lacking system Tesseract binaries in PATH.
4. **UNVERIFIED: Full Multi-Page Paper Comparison:** Document comparison does not summarize whole documents; it evaluates only up to 8 sampled chunks (`ai/rag_chain.py:278-280`).
5. **UNVERIFIED: Production Concurrency Beyond 100 Users:** Load tests verified stability up to 100 simulated concurrent users. Concurrency beyond 100 users under sustained write loads remains unverified on SQLite.

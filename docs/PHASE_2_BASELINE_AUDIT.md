# ResearchIQ — Phase 2: Baseline Architecture & System Audit

**Date:** 2026-11-05  
**Auditor:** Senior AI & QA Engineering Team  
**Git Branch:** `phase-2/integration-testing`  
**Base Commit:** `c27e701` (`feat(phase-1): complete core architecture, RAG pipeline, citation verification, and production Docker deployment`)  
**Repository:** `https://github.com/Arjun-0604/ResearchIQ.git`  
**Directory:** `C:\Users\sri20\Downloads\ai-research-document-agent-main\ai-research-document-agent-main`

---

## 1. Executive Summary

Phase 1 of **ResearchIQ (AI Research Document Agent)** achieved complete architectural implementation, unit test coverage, and documentation. This baseline audit assesses the actual system state, toolchains, runtime connectivity, and baseline test health prior to executing real-world integration tests.

### Initial Verdict
- **Application Codebase Integrity:** Verified. All Phase 1 modules, schemas, services, and routes are intact.
- **Git Synchronization:** Verified. Local `main` was synchronized with `origin/main` at commit `c27e701`. A dedicated branch `phase-2/integration-testing` was created for all Phase 2 activities.
- **Backend Unit Tests:** **49 / 49 passed** (100% pass rate in 7.40s).
- **Frontend Production Build:** **Passed** (`vite v5.4.21 build` completed with 0 errors in 27.18s).
- **Backend Service Startup:** **Verified**. FastAPI starts cleanly and connects to MongoDB. `/health` returns `{"status": "healthy", "database": "connected"}`.
- **Frontend Dev Server:** **Verified**. Vite dev server starts on port 5173 and responds with HTTP 200.
- **ChromaDB & Embeddings:** **Verified**. Local `all-MiniLM-L6-v2` embedding model runs offline; user-isolated vectorstore collections initialize successfully.
- **Docker Environment:** **Documented Blocker**. Docker CLI / Docker Desktop is not installed on this Windows host. Static configuration (Dockerfiles, Docker Compose, Nginx) was audited and verified.

---

## 2. Environment & Toolchain Inspection

| Component | Required / Configured | Installed Version | Status | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Operating System** | Windows 10/11 64-bit | Windows 11 | OK | PowerShell 5.1 environment |
| **Python** | Python 3.12+ | Python 3.12.10 | OK | Virtual environment at `backend/venv` |
| **Node.js** | Node.js 18+ | v24.22.0 | OK | System runtime |
| **npm** | npm 9+ | 11.19.1 | OK | Invoked via `npm.cmd` due to Windows ExecutionPolicy |
| **FastAPI** | 0.110+ | Installed | OK | Verified via backend venv |
| **Pytest** | 8+ / 9+ | 9.2.0 | OK | 49 unit tests executed |
| **Vite** | 5.x | 5.4.21 | OK | Production build succeeds |
| **MongoDB** | MongoDB 6+ / Atlas | MongoDB Atlas 7.0 | OK | Verified live connection & ping |
| **ChromaDB** | 0.5+ | Installed | OK | Persistent directory `./chroma_db` |
| **Docker Engine** | Docker 24+ | None | Blocker | Docker CLI not found in PATH on host |
| **Docker Compose**| Compose v2+ | None | Blocker | Blocked by missing Docker Engine |

---

## 3. Baseline Verification Results

### 3.1 Backend Test Suite (Pytest)
Command executed:
```powershell
& "ai-research-document-agent-main\backend\venv\Scripts\python.exe" -m pytest "ai-research-document-agent-main\backend"
```
**Results:**
- `test_auth_flow.py`: 2 passed
- `test_auth_service.py`: 2 passed
- `test_citation_verifier.py`: 8 passed
- `test_dependencies.py`: 5 passed
- `test_document_pipeline.py`: 1 passed
- `test_export_service.py`: 4 passed
- `test_main_lifespan.py`: 2 passed
- `test_research_graph.py`: 5 passed
- `test_retriever_cleanup.py`: 4 passed
- `test_retriever_hybrid.py`: 2 passed
- `test_settings_cors.py`: 3 passed
- `test_summarize_errors.py`: 5 passed
- `test_validation.py`: 6 passed
- **Total: 49 passed in 7.40s**

### 3.2 Frontend Production Build
Command executed:
```powershell
cd ai-research-document-agent-main\frontend; npm.cmd run build
```
**Results:**
- `dist/index.html`: 0.83 kB (gzip: 0.50 kB)
- `dist/assets/index-1FzidGCE.css`: 36.26 kB (gzip: 6.57 kB)
- `dist/assets/index-lE7BrZCg.js`: 450.45 kB (gzip: 135.28 kB)
- Build completed in 27.18s with 0 errors or warnings.

### 3.3 Application Server & Health Check
- Started FastAPI with `uvicorn app.main:app --host 127.0.0.1 --port 8000`.
- Health endpoint probe:
  ```powershell
  Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -Method Get
  ```
- Response:
  ```json
  {
      "status": "healthy",
      "database": "connected"
  }
  ```

### 3.4 ChromaDB & Vector Store
- Vectorstore initialized via `app.ai.retriever.get_vectorstore("test_baseline")`.
- Embedding model `all-MiniLM-L6-v2` loaded locally offline in HuggingFace cache.
- User collections isolated as `user_{user_id}`.

---

## 4. Architectural Analysis & Code Review

### 4.1 Security & Configuration
- **Environment Isolation:** Secrets (`MONGO_URI`, `JWT_SECRET`, `LLM_API_KEY`) are kept in uncommitted `backend/.env`. Tracked files only include safe `.env.example` templates.
- **CORS Configuration:** `app/config/settings.py` supports comma-separated string or list and strips whitespace; default origins include Vite dev ports (`5173`) and common ports.
- **Settings Path Sensitivity:** `Settings(BaseSettings)` specifies `env_file=".env"`. When running scripts outside the `backend/` directory, Pydantic searches for `.env` in the current working directory. Running commands from within `backend/` ensures `.env` is properly loaded.

### 4.2 Document & PDF Processing Pipeline
- Uses `PyPDFLoader` for structured text and page numbering.
- Scanned PDF detection: if extracted text length is under 30 characters, attempts OCR extraction via `pytesseract` and `pdf2image`.
- Chunking: `RecursiveCharacterTextSplitter` with `chunk_size=1000` and `chunk_overlap=200`.
- Metadata preservation: Stores `user_id`, `document_id`, `page` (1-based), `chunk_index`, and `ocr` flag.
- Safe error handling: If document contains no extractable text and OCR is not installed, gracefully marks document as `status="failed"` with descriptive guidance instead of crashing.

### 4.3 RAG Pipeline & Citation Verification
- Hybrid retrieval: Dense semantic vector search + lexical token overlap scoring (`_compute_lexical_overlap`).
- Citation verifier:
  - Extracts assertions and claims from LLM response.
  - Computes semantic similarity against source context chunks.
  - Verifies exact numerical facts and figures.
  - Flags unsupported assertions as hallucinations and computes a deterministic `hallucination_score` and `citation_fidelity`.

### 4.4 LangGraph Autonomous Research Workflow
- Graph State contains: `question`, `user_id`, `document_ids`, `route`, `document_evidence`, `web_evidence`, `combined_evidence`, `answer`, `status`, `verification`.
- Nodes: `analyze_query` -> `route_research` -> `retrieve_documents` -> `web_research` (Tavily or DuckDuckGo fallback) -> `collect_evidence` -> `generate_answer` -> `verify_citations` -> `END`.
- Fallbacks: If LLM fails or external search fails, graceful degradation paths are defined so the workflow does not silently abort.

### 4.5 Docker & Deployment Architecture
- `docker-compose.yml`: Defines `mongodb`, `backend`, and `frontend` services with persistent named volumes (`mongodb_data`, `backend_chroma`, `backend_uploads`).
- `backend/Dockerfile`: Multi-layer Python 3.12 slim with `build-essential` and `curl`.
- `frontend/Dockerfile`: Multi-stage build with `node:20-alpine` build stage and `nginx:alpine` production server.
- `frontend/nginx.conf`: Nginx reverse proxy configured to forward `/api/` and `/health` to `backend:8000`, with SSE unbuffering (`proxy_buffering off`) for real-time streaming.

---

## 5. Phase 2 Scope & Testing Plan

1. **Stage 1: Environment & Startup Validation** (Complete - verified baseline).
2. **Stage 2: Backend & Database Integration** (Real live database reads/writes, collection creation, indexing, test isolation).
3. **Stage 3: Authentication & Security** (Register, login, JWT verification, expired token rejection, cross-user data isolation).
4. **Stage 4: PDF Document Processing** (Real PDFs: text, multi-page, tabular, invalid/corrupt, metadata and chunk verification).
5. **Stage 5: RAG Pipeline & AI Answer Quality** (Real retrieval, LLM question answering, citation verification, refusal handling).
6. **Stage 6: Research Workflow & LangGraph** (End-to-end multi-step graph execution, state transitions, report generation).
7. **Stage 7: Frontend & Backend Integration** (Full UI smoke test, API contract compatibility, SSE streaming).
8. **Stage 8: Docker & Deployment Review** (Static container analysis and readiness documentation due to host Docker absence).
9. **Stage 9: Regression & Final Stabilization** (Complete test suite re-run, documentation update, Git check).

---

## 6. Baseline Audit Sign-off

- **Baseline Status:** PASS (All unit tests pass, build clean, services start, DB connects).
- **Application Code Modification Status:** 0 code changes made during baseline audit.
- **Next Action:** Proceed to real-world integration testing and test data creation.


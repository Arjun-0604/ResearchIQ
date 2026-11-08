# 🔬 ResearchIQ — AI Research Document Agent

<div align="center">

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![LangGraph](https://img.shields.io/badge/LangGraph-0.2-FF6F00?logo=langchain&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-WAL_Mode-003B57?logo=sqlite&logoColor=white)
![ChromaDB](https://img.shields.io/badge/ChromaDB-Vector_Store-FF6B35)
![Tests](https://img.shields.io/badge/Tests-156%2F157_passing-brightgreen)
![Playwright](https://img.shields.io/badge/E2E-12%2F12_Playwright-2EAD33?logo=playwright&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-blue)

**An enterprise-grade, agentic document intelligence and autonomous research platform.**<br/>
Upload PDFs → Hybrid Retrieval (Dense + Lexical) → Cross-Encoder NLI Reranking → Claim-Level Citation Verification → Visual PDF Provenance → Autonomous Multi-Step LangGraph Research.

[Status](#-final-verification-status--production-readiness-qualification) · [Features](#-key-features) · [Architecture](#-system-architecture) · [Deep Technical Pillars](#-deep-technical-pillars) · [Evaluation](#-rag-evaluation--benchmarking) · [Quick Start](#-quick-start) · [Docker Deployment](#-docker-deployment) · [Verification & Tests](#-testing--quality-assurance)

</div>

---

## 🚦 Final Verification Status & Production Readiness Qualification

> **Overall Project Status:**
> **ResearchIQ Version 1 — Development Complete, GitHub Published, Local Runtime Verified. External LLM and Docker Runtime Verification Pending.**

To provide an accurate, transparent engineering baseline for reviewers and contributors, the current status of ResearchIQ is categorized across four distinct verification tiers:

### 1. Implemented Features
- **Full Phase 0–8 Architecture:** Native PDF text extraction & OCR fallback, hybrid dense + lexical retrieval, cross-encoder NLI reranking (`nli-deberta-v3-small`), claim-level veracity classification, visual PDF provenance highlighting in React/PDF.js, autonomous LangGraph agentic research graph with web fallback, Server-Sent Events (SSE) streaming, SQLite Write-Ahead Logging (WAL), sliding-window rate limiting with anti-spoofing proxy defense, additive token and cost telemetry persistence (`UsageTelemetry`), and hardened Content Security Policy (`script-src 'self'`).
- **Container Configurations:** Multi-stage Dockerfiles (`backend/Dockerfile`, `frontend/Dockerfile`), `nginx.conf` reverse proxy, and `docker-compose.yml`.

### 2. Verified Through Automated Tests
- **Backend Test Suite (pytest):** **156 passed, 1 skipped** across 25 modules in standard offline execution mode (exit code 0).
- **Frontend Production Build:** Vite v5.4.21 transformed 1,761 modules into production assets with zero errors (13.68s).
- **Playwright E2E Suite:** **12 passed, 0 failed** in Chromium (20.7s) validating complete user journeys from landing to auth, uploads, chat streaming, research dossiers, and visual PDF citation provenance.
- **Retrieval Benchmark:** Live ChromaDB dense search and Cross-Encoder reranking benchmark passed with MRR 1.000 and Precision@1 1.000 (`test_chromadb_retrieval_benchmark.py`).

### 3. Verified Through Real Local Application Runtime Testing (Nov 8, 2026)
- **Backend Runtime:** FastAPI / Uvicorn server started on `http://127.0.0.1:8000`, completed lifespan startup, and responded with HTTP 200 OK (`{"status": "healthy", "database": "connected"}`).
- **Frontend Runtime:** Vite web server started on `http://127.0.0.1:5173`, delivering the Single Page Application (HTTP 200 OK).
- **Authentication Lifecycle:** User registration, password verification, login, JWT issuance, profile inspection (`/api/auth/me`), and account deletion verified with HTTP 200 OK.
- **Document & Workspace APIs:** Authenticated document listing, workspace stats, conversation listing, and research tasks responded successfully with HTTP 200 OK.
- **PDF Upload, Processing & Streaming:** Synthetic test PDF uploaded, ingested, verified via streaming endpoint (`GET /api/documents/{id}/file` returning `application/pdf`), and cleanly deleted without residual files.
- **Browser Interaction & Viewer:** Playwright Chromium tests verified that clicking citation badges opens the accessible PDF Viewer dialog and navigates directly to the cited page (2/2 passed).
- **Zero Server Errors:** No HTTP 500 errors or unhandled exceptions occurred in backend or browser console logs. Both daemon test servers were stopped cleanly with ports released.
- *Note:* This constitutes successful **local runtime verification**, not proof of public production deployment.

### 4. Features Not Yet Verified in a Real External Production Environment

> [!WARNING]
> #### OpenRouter Live LLM Integration Status
> **NOT VERIFIED IN THIS RELEASE AUDIT — LIVE EXTERNAL LLM REQUEST NOT EXECUTED.**
> The external OpenRouter API integration is implemented in application code and verified via unit tests and synthetic mocks. However, live external inference requests were deliberately gated during this release audit to preserve API credit quotas. Existing automated tests and mocks do not establish successful live provider inference. A successful live request using a valid API key with positive quota is still required to verify the external integration. No claim of successful live LLM generation is made in this release audit.

> [!WARNING]
> #### Docker Container Runtime Status
> **NOT VERIFIED — DOCKER IMAGE BUILD AND CONTAINER RUNTIME NOT EXECUTED.**
> Dockerfiles and `docker-compose.yml` configurations are authored, linted, and audited. However, the Docker CLI/daemon was unavailable on the local verification host machine (`CommandNotFoundException`). Static configuration review does not prove successful image building, container startup, healthcheck transitions, or inter-container networking. Actual container execution remains unverified until run on a Docker-equipped host. ResearchIQ is not currently claimed as Docker-deployed or production-deployed.

---

## 🎯 Problem Statement

Traditional enterprise document search relies on basic keyword lookups or naive vector similarity, leading to four fundamental failure modes:
1. **Semantic Drift & Keyword Blindness:** Pure dense retrieval misses exact keywords, serial numbers, and regulatory codes, while pure keyword search misses synonyms.
2. **Hallucination & Ungrounded Claims:** LLMs synthesize authoritative-sounding responses that cannot be traced back to specific source pages or documents.
3. **Lack of Visual Verification:** Users cannot audit *where* in a 100-page PDF an AI drew its conclusion.
4. **Prompt Injection & Data Tampering:** Adversarial text embedded within uploaded documents can break prompt delimiter structures and hijack model behavior.

**ResearchIQ** solves these challenges through a unified, production-hardened platform featuring **Hybrid RAG**, **Cross-Encoder NLI Reranking**, **LangGraph Autonomous Research**, **Claim-Level Citation Verification with Visual PDF Provenance**, and **Structural Prompt-Injection Defenses**.

---

## ✨ Key Features

| Capability | Engineering Highlights |
| :--- | :--- |
| 📄 **Native PDF Ingestion & OCR** | Text extraction via native `pypdf.PdfReader` with automated OCR fallback for scanned papers and corrupted text streams. |
| 🔍 **Hybrid Retrieval Engine** | 70% dense cosine vector similarity (`all-MiniLM-L6-v2`) + 30% lexical n-gram overlap with reciprocal score thresholding. |
| ⚖️ **Cross-Encoder NLI Reranker** | Natural Language Inference reranking (`nli-deberta-v3-small`) scoring premise-hypothesis entailment for high precision context ranking. |
| 🎯 **Claim-Level Veracity Verification** | Automated claim extraction decomposing AI answers into atomic sentences; scores each claim as `supported`, `partially supported`, or `unsupported`. |
| 🔎 **Visual PDF Provenance** | Interactive in-app PDF viewer modal with direct page navigation and automatic text bounding-box highlighting for cited excerpts. |
| 🔬 **LangGraph Autonomous Agent** | Multi-step agentic research graph: dynamic query decomposition, conditional routing (documents vs web vs both), evidence aggregation, and synthesis. |
| ⚡ **Real-Time SSE Streaming** | Live token-by-token LLM generation and real-time agent execution progress via Server-Sent Events with resilient client auto-reconnect. |
| 🛡️ **P0 Application Security** | Strict cross-tenant IDOR scoping, XML delimiter injection neutralization (`SafePromptStr`), sliding-window rate limiting, and PDF magic-byte checks. |
| 📊 **Offline RAG Benchmark** | Golden dataset benchmark measuring Hit Rate@K, MRR, generation faithfulness, and citation attribution accuracy. |
| 🐳 **Production Containerization** | Hardened Dockerfiles (non-root `appuser`, healthchecks, volume mounts) and optimized NGINX static asset caching. |

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    subgraph Client["Frontend Layer (React 18 + Vite + Tailwind CSS)"]
        UI["Reactive Web SPA"]
        Viewer["PDF Viewer Modal<br/>(Visual Provenance & Focus Trap)"]
        SSEListener["SSE Stream Listener<br/>(Auto-Reconnection Resilience)"]
    end

    subgraph Gateway["Reverse Proxy / Ingress"]
        NGINX["NGINX Alpine Gateway<br/>(Gzip, Immutable Caching, Proxy Buffering Off)"]
    end

    subgraph Backend["Application Server (FastAPI + Python 3.12)"]
        Security["Security Middlewares<br/>(Headers, Rate Limiter, Auth Scoping)"]
        Router["API Routers<br/>(/auth, /documents, /chat, /research)"]

        subgraph AISubsystem["AI & Agentic Subsystem"]
            RAG["Hybrid RAG Pipeline<br/>(Dense Cosine + Lexical Overlap)"]
            Reranker["Cross-Encoder Reranker<br/>(DeBERTa-v3 NLI Entailment)"]
            Graph["LangGraph StateGraph<br/>(Planner, Web Search, Evidence Synth)"]
            Verifier["Claim Verifier<br/>(Atomic Decomposition & Provenance)"]
            SafePrompt["SafePromptStr<br/>(XML Delimiter Escaping Engine)"]
        end
    end

    subgraph Storage["Persistent Storage Layer (Named Volumes)"]
        SQLite[("SQLite 3 (WAL Mode)<br/>Users, Documents, Research Dossiers")]
        ChromaDB[("ChromaDB Vector Store<br/>User-Isolated Collections")]
        Uploads[("Filesystem Storage<br/>UUID-Prefixed PDF Files")]
    end

    UI --> NGINX
    NGINX -->|/api/ & /health| Security
    Security --> Router
    Router --> AISubsystem
    Router --> SQLite
    RAG --> ChromaDB
    Router --> Uploads
    Viewer -.->|Range Request /stream| Router
```

---

## 🔬 Deep Technical Pillars

### 1. Hybrid Retrieval (Dense Vector + Lexical Overlap)
Pure semantic embeddings can struggle with alphanumeric codes (e.g., patent numbers, financial tickers). ResearchIQ implements a hybrid scoring function:
$$\text{Score}(q, d) = 0.70 \cdot \text{CosineSimilarity}(\vec{e}_q, \vec{e}_d) + 0.30 \cdot \text{LexicalOverlap}(q, d)$$
- **Dense Component:** 384-dimensional dense vectors generated via `all-MiniLM-L6-v2` in ChromaDB.
- **Lexical Component:** Token n-gram overlap scoring exact token matches and acronyms.
- **Deduplication:** Chunks sharing high lexical overlap from the same document page are merged to eliminate redundant context windows.

### 2. Cross-Encoder NLI Reranking
Top candidate chunks retrieved from the hybrid stage are passed through a cross-encoder model (`cross-encoder/nli-deberta-v3-small`). Unlike bi-encoders that encode queries and documents separately, the cross-encoder computes cross-attention across all tokens simultaneously, calculating the probability that the chunk entails the query premise:
$$\text{Relevance} = P(\text{Entailment} \mid \text{Query}, \text{Chunk})$$

### 3. LangGraph Autonomous Research StateGraph
Complex research questions are orchestrated through a cyclic state graph in LangGraph:

```mermaid
flowchart LR
    Start([User Question]) --> PlanNode[query_analysis<br/>Decompose into Sub-Questions]
    PlanNode --> Decision{Route Intent}
    Decision -->|documents| DocNode[retrieve_documents<br/>Hybrid Semantic Search]
    Decision -->|web| WebNode[web_research<br/>DuckDuckGo Evidence Extraction]
    Decision -->|both| BothNode[parallel_retrieval<br/>Internal Files + External Web]
    DocNode --> SynthNode[generate_answer<br/>Multi-Source Synthesis]
    WebNode --> SynthNode
    BothNode --> SynthNode
    SynthNode --> VerifyNode[verify_citations<br/>Claim-Level NLI Verification]
    VerifyNode --> End([Dossier Complete + SSE Event])
```

### 4. Claim-Level Citation Verification & Visual Provenance
1. **Sentence Splitting:** Synthesized answers are decomposed into atomic claims using punctuation-aware regex filtering.
2. **Entailment Scoring:** Each claim is scored against the retrieved context passage.
3. **Veracity Classification:** Claims with entailment confidence $\ge 0.75$ are marked `supported`; $0.40 \le c < 0.75$ as `partially_supported`; $< 0.40$ as `unsupported`.
4. **Visual PDF Viewer:** When a user clicks a citation trigger `[Doc: annual_report.pdf, Page: 4]`, the viewer opens the target PDF, jumps directly to the cited page, and renders an active highlight box over the exact cited text snippet.

### 5. Defensive Prompt-Injection Isolation (F-03 Mitigation)
All external documents and web evidence are interpolated into structured boundary tags:
`<untrusted_document_context>` and `<untrusted_evidence>`.
To prevent adversarial breakout attacks (where malicious text contains closing `</untrusted_document_context>` tags), the `SafePromptStr` class pre-processes all interpolated string parameters:
```python
UNTRUSTED_DELIMITER_PATTERN = re.compile(
    r"<\s*(/*)\s*(untrusted_document_context|untrusted_evidence)[^>]*>",
    re.IGNORECASE
)
# Replaces structural tags with safe entities:
# </untrusted_document_context> -> &lt;/untrusted_document_context&gt;
```

---

## 📊 RAG Evaluation & Benchmarking

ResearchIQ includes an automated evaluation benchmark (`backend/tests/test_rag_evaluation.py`) executing against a curated 16-sample golden dataset (`backend/tests/fixtures/eval_dataset.json`):

| Evaluation Metric | Target Benchmark | Achieved Test Score | Assessment |
| :--- | :--- | :--- | :--- |
| **Hit Rate@K** | $\ge 0.85$ | **1.00 (100%)** | Top-$K$ candidate chunks contain ground-truth context. |
| **Mean Reciprocal Rank (MRR)** | $\ge 0.75$ | **1.00** | Ground-truth context consistently ranks at index 1. |
| **Generation Faithfulness** | $\ge 0.80$ | **High Entailment** | Synthesized claims strictly entailed by provided premise. |
| **Citation Attribution** | $\ge 0.90$ | **1.00** | Extracted citations correctly match document ID and page index. |

> [!NOTE]
> **Synthetic Benchmark Boundary:** These evaluation scores validate the deterministic scoring algorithms and metric pipelines against curated fixtures. They represent synthetic benchmark scores and are distinct from live production retrieval benchmarks against uncurated multi-gigabyte vector databases.

---

## 🛠️ Technology Stack

| Domain | Technology / Library | Version | Role in Architecture |
| :--- | :--- | :--- | :--- |
| **Backend** | Python / FastAPI | 3.12 / 0.115 | Asynchronous REST and SSE streaming API |
| **ORM & DB** | SQLAlchemy / SQLite | 2.0 / WAL | Local relational metadata with Write-Ahead Logging |
| **Vector Store** | ChromaDB | 0.5.x | User-isolated persistent dense vector storage |
| **Embeddings** | HuggingFace `all-MiniLM-L6-v2` | 384-dim | Local sentence transformers (zero API cost) |
| **Reranking** | `cross-encoder/nli-deberta-v3-small` | HuggingFace | Natural Language Inference entailment scoring |
| **Agent Workflow**| LangGraph / LangChain Core | 0.2.x | Multi-step agentic graph orchestration |
| **PDF Processing**| `pypdf` / PyTesseract | Native | Standard text extraction with OCR fallback |
| **Frontend** | React 18 / Vite / Tailwind CSS | 18.3 / 5.4 | Single Page Application with Lucide icons |
| **PDF Viewer** | `pdfjs-dist` | 4.x | Canvas-based PDF rendering with text-layer highlights |
| **E2E Testing** | Playwright | 1.48+ | Chromium-based headless end-to-end user journeys |
| **Deployment** | Docker / Docker Compose / NGINX | 24+ / Alpine | Production containerization and reverse proxy |

---

## 🚀 Quick Start

### Prerequisites
- Python 3.12+
- Node.js 20+
- An API key from [OpenRouter](https://openrouter.ai/keys) (or OpenAI-compatible provider)

### 1. Clone the Repository
```bash
git clone https://github.com/Arjun-0604/ResearchIQ.git
cd ResearchIQ
```

### 2. Configure Environment Variables
```bash
cp .env.example .env
# Edit .env and supply your LLM_API_KEY and a generated JWT_SECRET
```

### 3. Backend Setup
```bash
cd backend
python -m venv venv
# On Windows:
.\venv\Scripts\activate
# On Linux / macOS:
source venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 4. Frontend Setup
```bash
cd frontend
npm install
npm run dev
# Application will be accessible at http://localhost:5173
```

---

## 🐳 Docker Deployment

ResearchIQ includes multi-stage container configurations with persistent named volumes, unprivileged users, and NGINX reverse-proxy:

> [!NOTE]
> **Container Runtime Status:** **NOT VERIFIED — DOCKER IMAGE BUILD AND CONTAINER RUNTIME NOT EXECUTED.**
> Container configurations (`backend/Dockerfile`, `frontend/Dockerfile`, and `docker-compose.yml`) are authored and audited. However, runtime container execution was not performed on the Windows verification host machine. Testing containerized startup must occur on a Docker-equipped host.

```bash
# 1. Prepare production environment file
cp .env.example .env
# Set JWT_SECRET and LLM_API_KEY in .env

# 2. Build and start containers
docker compose up -d --build

# 3. Verify health
docker compose ps
curl http://localhost:8000/health
# Expected: {"status": "healthy", "database": "connected"}
```

---

## 🧪 Testing & Quality Assurance

ResearchIQ enforces high testing standards across unit, integration, security, and browser levels:

```bash
# Run the complete backend test suite (157 items — 156 passed, 1 skipped)
cd backend
python -m pytest tests -v

# Run Phase 7 & 8 Security and Production Readiness suites
python -m pytest tests/test_phase7_security_hardening.py tests/test_phase8_production_readiness.py -v

# Run RAG evaluation benchmark suite
python -m pytest tests/test_rag_evaluation.py -v

# Run Frontend Vite production build
cd frontend
npm run build

# Run Playwright End-to-End browser test suite (12 journeys)
cd frontend
node node_modules/@playwright/test/cli.js test --reporter=list
```

---

## 🔒 Security Architecture

- **Cross-Tenant IDOR Guard:** All document retrieval queries, chat sessions, and research tasks enforce `Document.user_id == current_user.id`.
- **Sliding-Window Rate Limiting with Proxy Spoofing Defense:** In-memory rate limiting throttles `/login` (5/min), `/register` (5/min), `/upload` (10/min), and `/research` (20/min). Untrusted forwarded headers (`X-Forwarded-For`) are ignored unless sent by designated trusted reverse proxies.
- **Content Security Policy (CSP):** Restrictive CSP configured across ASGI middleware and NGINX reverse-proxy (`default-src 'self'`, `object-src 'none'`, `frame-ancestors 'none'`, `worker-src 'self' blob:`).
- **Background Task Cancellation:** Explicit cancellation endpoint (`POST /api/research/{id}/cancel`) allows users to terminate running research tasks safely.
- **PDF Magic Bytes Validation:** Uploads validate `%PDF` file header signatures before saving to disk.
- **Path Traversal Defense:** `os.path.basename` neutralizes directory traversal sequences (`..`, `/`, `\`); prepends UUID hex identifiers.
- **Defensive HTTP Headers:** Automatically emits `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`.
- **Password Limit Enforced:** Passwords exceeding 72 UTF-8 bytes are rejected before bcrypt hashing.

---

## 📋 Audit Findings & Operational Limitations

### Core Audit Findings (F-01 through F-07)
- **F-01 (Live ChromaDB Retrieval Benchmark):** Original finding: No live ChromaDB retrieval benchmark; existing synthetic evaluation tests did not establish real retrieval performance. **Remediated** via `test_chromadb_retrieval_benchmark.py` running live ChromaDB ingestion, dense retrieval, and Cross-Encoder reranking across multi-tenant synthetic corpora (MRR: 1.000, Precision@1: 1.000). Controlled synthetic evaluation does not replace domain-specific production evaluations.
- **F-02 (Token & Cost Telemetry Persistence):** Original finding: Token and cost telemetry calculations are not persisted in the database/API. **Remediated** via `TokenTelemetry` schema, cost estimation lookup, ORM columns on `messages` and `research_tasks`, `UsageTelemetry` model, and additive, reversible database migration (`add_telemetry.py`). Full persistence implemented across all 4 pipelines: synchronous chat, streaming chat (SSE), document summarization (map-reduce), and agentic research.
- **F-03 (Prompt-Injection Delimiter Breakout):** Prompt-injection delimiter breakout was fixed in Phase 7 using untrusted-content sanitization (`SafePromptStr`) and verified with regression tests.
- **F-04 (Rate-Limiter Single-Worker Operation):** Rate limiting is in-memory and requires single-worker operation (`--workers 1`); multi-worker deployment requires shared state such as Redis. Hardened against spoofed `X-Forwarded-For` headers with `RATE_LIMIT_TRUSTED_PROXIES`.
- **F-05 (Background Task Cancellation & Reconnect Lifecycle):** Original finding: Client disconnection does not necessarily cancel background LangGraph execution. **Remediated** with explicit cancellation endpoint (`POST /api/research/{id}/cancel`) and task handle registry, while preserving autonomous execution on SSE disconnect to allow reconnecting clients to retrieve persisted results.
- **F-06 (Content Security Policy):** Original finding: A Content Security Policy (CSP) remains a deployment/reverse-proxy consideration. **Remediated** with strict CSP directives configured in ASGI middleware and NGINX reverse proxy (`default-src 'self'`, `script-src 'self'`, `object-src 'none'`, `frame-ancestors 'none'`, `worker-src 'self' blob:`, `connect-src 'self' https://unpkg.com;`). Development-only localhost origins (`http://localhost:8000`, `ws://localhost:5173`) are isolated to development mode.
- **F-07 (Playwright CI Integration):** Original finding: Playwright tests are not part of the standard GitHub Actions workflow. **Remediated** with a dedicated `playwright-e2e` CI job in `.github/workflows/ci.yml` installing Chromium and uploading report artifacts.

### Preserved Operational Limitations
- **Docker Container Runtime Status:** **NOT VERIFIED — DOCKER IMAGE BUILD AND CONTAINER RUNTIME NOT EXECUTED.** Docker CLI was unavailable on the local Windows verification host (`CommandNotFoundException`). Container configurations are authored, linted, and audited, but runtime container build and execution must occur on a Docker-equipped host.
- **OpenRouter Live LLM Integration Status:** **NOT VERIFIED IN THIS RELEASE AUDIT — LIVE EXTERNAL LLM REQUEST NOT EXECUTED.** Gated offline via `RESEARCHIQ_RUN_LIVE_LLM_TESTS=1` to preserve API credit quotas. Existing automated tests and mocks do not establish successful live provider inference; a successful live request with an active API key and available quota is required to verify the external integration.

---

## 📄 License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.

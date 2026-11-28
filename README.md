# 🔬 ResearchIQ — AI Research Document Agent

<div align="center">

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![LangGraph](https://img.shields.io/badge/LangGraph-0.2-FF6F00?logo=langchain&logoColor=white)
![ChromaDB](https://img.shields.io/badge/ChromaDB-Vector_Store-FF6B35)
![SQLite](https://img.shields.io/badge/SQLite-WAL_Mode-003B57?logo=sqlite&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose_Verified-2496ED?logo=docker&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-277%2F279_passing-brightgreen)
![Playwright](https://img.shields.io/badge/E2E-29_Playwright_Specs-2EAD33?logo=playwright&logoColor=white)

**An enterprise-grade, agentic document intelligence and autonomous research platform.**<br/>
Upload Multi-Page PDFs → Hybrid Retrieval (Dense + Lexical) → Cross-Encoder Neural Reranking → Claim-Level Citation Verification → Interactive PDF Text Highlighting (Autonomous Research) → Autonomous Multi-Step LangGraph Research.

[Status](#-verification-status--portfolio-readiness) · [Problem Statement](#-problem-statement) · [Features](#-key-features) · [Architecture](#-system-architecture) · [Deep Technical Pillars](#-deep-technical-pillars) · [Evaluation](#-rag-evaluation--benchmarking) · [Docker Setup](#-docker-deployment) · [Testing](#-testing--quality-assurance) · [Security](#-security--tenant-isolation) · [Screenshots](#-application-ui-walkthrough) · [Limitations](#-known-limitations--disclosure) · [Demo Guide](docs/PROJECT_DEMO_GUIDE.md) · [Interview Prep](docs/INTERVIEW_PREPARATION.md) · [Resume Entry](docs/RESUME_PROJECT_ENTRY.md)

</div>

---

## 🚦 Verification Status & Portfolio Readiness

> **Overall Project Status: Version 1 Release Candidate — Local & Docker RAG Verified**
> Complete full-stack implementation with verified local runtime, containerized multi-service deployment, offline vector embeddings, automated citation verification, and comprehensive test coverage.

### 1. Implemented & Verified Capabilities
- **End-to-End Containerized Architecture:** Multi-container Docker deployment (FastAPI backend + React SPA served via NGINX reverse proxy). Both containers operate with continuous automated healthchecks (`Up (healthy)`) and run as an unprivileged application user (`appuser`, UID `10001`).
- **Offline Local Transformer Embeddings:** Hugging Face `sentence-transformers/all-MiniLM-L6-v2` runs in pure offline mode (`HF_HUB_OFFLINE=1`, `local_files_only=True`) via a read-only host cache bind mount. Generates 384-dimensional dense vectors without requiring external model downloads at runtime.
- **Real PDF Ingestion & ChromaDB Indexing:** Multi-page PDF uploads process to `ready` state, segmenting structured text chunks, generating dense embeddings, and indexing vectors into isolated ChromaDB collections inside Docker named volumes.
- **Empirical Semantic Retrieval & Tenant Isolation:** Evaluated via in-container live vector queries and automated benchmarks (MRR: 1.000, Precision@1: 1.000 on a controlled synthetic technical retrieval benchmark consisting of 4 queries and 6 chunks). Cross-tenant queries return 0 chunks, and unauthorized document access is blocked with `HTTP 403 Forbidden`.
- **Automated Citation Veracity Engine:** Decomposes synthesized answers into atomic claims, validates factual grounding against source context combining bi-encoder semantic cosine similarity, lexical token overlap, and numerical consistency heuristics, and maps claims directly to source document pages and character offsets.
- **Publication-Ready Dossier Export:** Generates valid, downloadable reports in PDF (ReportLab), Word (`.docx`), and Markdown formats.

### 2. Operational Limitations & Honest External Disclosure
- **Live External LLM Generation Gated:** Generative answer synthesis interfaces with any OpenAI-compatible provider (configured for OpenRouter). During the baseline live verification on the free tier, OpenRouter returned upstream `HTTP 429` (credit quota exhausted). In compliance with strict zero-cost portfolio constraints, credit purchases and unvetted paid fallbacks were prohibited. The full agentic research graph and RAG context retrieval are verified with deterministic integration tests and offline embeddings, while live generative responses require an active external API quota or local inference server (e.g., Ollama).

---

## 🎯 Problem Statement

Traditional enterprise document search relies on basic keyword search or naive vector similarity, leading to four fundamental failure modes:
1. **Semantic Drift & Keyword Blindness:** Pure dense vector retrieval misses exact technical identifiers, part numbers, and regulatory codes, while pure keyword search misses conceptual synonyms.
2. **Hallucination & Ungrounded Claims:** LLMs synthesize authoritative-sounding responses that cannot be traced back to specific source passages or page numbers.
3. **Lack of Visual Verification:** Users cannot audit *where* in a 100-page PDF an AI drew its conclusion.
4. **Prompt Injection & Data Tampering:** Adversarial text embedded within uploaded documents can break prompt delimiter structures and hijack model behavior.

**ResearchIQ** solves these challenges through a unified, production-hardened platform featuring **Hybrid RAG**, **Cross-Encoder Neural Reranking**, **LangGraph Autonomous Research**, **Claim-Level Citation Verification with Visual PDF Provenance (Autonomous Research Workspace)**, and **Structural Prompt-Injection Defenses**.

---

## ✨ Key Features

| Capability | Engineering Highlights |
| :--- | :--- |
| 📄 **Native PDF Ingestion & OCR** | Text extraction via native `pypdf.PdfReader` with automated PyTesseract OCR fallback for scanned papers (pre-installed in Docker image via `tesseract-ocr` & `poppler-utils`; optional on bare-metal host). |
| 🔍 **Hybrid Retrieval Engine** | 70% dense cosine vector similarity (`all-MiniLM-L6-v2`) + 30% lexical n-gram token overlap with reciprocal score calibration. |
| ⚖️ **Cross-Encoder Neural Reranker** | Neural passage reranking (`cross-encoder/ms-marco-MiniLM-L-6-v2`) scoring query-passage cross-attention with automated circuit-breaker fallback. |
| 🎯 **Claim-Level Veracity Verification** | Automated claim verification combining bi-encoder semantic cosine similarity, lexical token overlap, and numerical consistency heuristics; scores claims as `supported`, `partially supported`, or `unsupported`. |
| 🔎 **Visual PDF Provenance** | Interactive in-app PDF viewer in the Autonomous Research workspace powered by `pdfjs-dist`, deriving highlight positions from PDF.js text-layer information and anchor phrases (interactive chat displays static citation badges). |
| 🔬 **LangGraph Autonomous Agent** | Multi-step agentic research graph: dynamic query decomposition, conditional routing (documents vs web vs both), evidence aggregation, and synthesis. |
| ⚡ **Real-Time SSE Streaming** | Live token-by-token LLM generation and real-time agent execution progress via Server-Sent Events with resilient client auto-reconnect. |
| 🛡️ **P0 Application Security** | Strict cross-tenant IDOR scoping, XML delimiter injection neutralization (`SafePromptStr`), sliding-window rate limiting, and PDF magic-byte checks. |
| 📊 **Offline RAG Benchmark** | Golden dataset benchmark measuring Hit Rate@K, MRR, generation faithfulness, and citation attribution accuracy (MRR 1.000 / Precision@1 1.000 achieved on a controlled synthetic technical retrieval benchmark of 4 queries and 6 chunks). |
| 🐳 **Production Containerization** | Hardened Dockerfiles (non-root `appuser`, healthchecks, named volumes, read-only host model cache mount) and NGINX reverse proxy. |
| 📑 **Multi-Format Export** | Automated generation of research dossiers into publication-quality PDF (ReportLab), Microsoft Word (`.docx`), and Markdown formats. |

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
            Reranker["Cross-Encoder Reranker<br/>(MS-MARCO MiniLM Cross-Attention)"]
            Graph["LangGraph StateGraph<br/>(Planner, Web Search, Evidence Synth)"]
            Verifier["Claim Verifier<br/>(Atomic Decomposition & Provenance)"]
            SafePrompt["SafePromptStr<br/>(XML Delimiter Escaping Engine)"]
        end
    end

    subgraph Storage["Persistent Storage Layer (Named Volumes & Bind Mounts)"]
        SQLite[("SQLite 3 (WAL Mode)<br/>Users, Documents, Research Dossiers")]
        ChromaDB[("ChromaDB Vector Store<br/>User-Isolated Collections")]
        Uploads[("Filesystem Storage<br/>UUID-Prefixed PDF Files")]
        ModelCache[("Host Hugging Face Cache<br/>Read-Only Mount (:ro)")]
    end

    UI --> NGINX
    NGINX -->|/api/ & /health| Security
    Security --> Router
    Router --> AISubsystem
    Router --> SQLite
    RAG --> ChromaDB
    RAG --> ModelCache
    Router --> Uploads
    Viewer -.->|Range Request /stream| Router
```

---

## 🔬 Deep Technical Pillars

### 1. Hybrid Retrieval (Dense Vector + Lexical Overlap)
Pure semantic embeddings can struggle with exact alphanumeric strings (e.g., patent numbers, financial metrics). ResearchIQ implements a calibrated hybrid scoring function:
$$\text{Score}(q, d) = 0.70 \cdot \text{CosineSimilarity}(\vec{e}_q, \vec{e}_d) + 0.30 \cdot \text{LexicalOverlap}(q, d)$$
- **Dense Component:** 384-dimensional dense vectors generated via `all-MiniLM-L6-v2` in ChromaDB with Euclidean-to-cosine distance calibration: $\text{Relevance} = 1.0 - \frac{d^2}{4.0}$.
- **Lexical Component:** Token-set keyword overlap (`_compute_lexical_overlap`) scoring exact technical keywords and alphanumeric codes.
- **Deduplication:** Candidate passages sharing high lexical overlap from the same document page are merged to eliminate redundant context windows.
- **Candidate Pool Retrieval:** Retrieves `fetch_k = min(max(k * multiplier, min_pool), max_pool)` before reranking.
- **Algorithm Transparency:** ResearchIQ Version 1 strictly uses dense-lexical weighted score combination and neural reranking; it does not implement Okapi BM25 inverted indices or Reciprocal Rank Fusion (RRF).

### 2. Cross-Encoder Neural Reranking
Top candidate chunks retrieved from the hybrid stage pass through a cross-encoder model (`cross-encoder/ms-marco-MiniLM-L-6-v2`). Unlike bi-encoders that encode queries and documents independently, the cross-encoder computes cross-attention across all tokens simultaneously:
$$\text{Relevance} = \sigma(\text{Logit}(\text{Query}, \text{Chunk}))$$
- **Circuit Breaker:** If model initialization or inference fails (e.g., memory exhaustion), retrieval gracefully falls back to Euclidean-calibrated bi-encoder scores without failing the user request.

### 3. LangGraph Autonomous Research StateGraph
Complex research questions are orchestrated through a cyclic multi-agent graph in LangGraph:

```mermaid
flowchart LR
    Start([User Question]) --> PlanNode[query_analysis<br/>Decompose into Sub-Questions]
    PlanNode --> Decision{Route Intent}
    Decision -->|documents| DocNode[retrieve_documents<br/>Hybrid Semantic Search]
    Decision -->|web| WebNode[web_research<br/>Tavily Evidence Extraction]
    Decision -->|both| BothNode[parallel_retrieval<br/>Internal Files + External Web]
    DocNode --> SynthNode[generate_answer<br/>Multi-Source Synthesis]
    WebNode --> SynthNode
    BothNode --> SynthNode
    SynthNode --> VerifyNode[verify_citations<br/>Claim-Level Citation Verification]
    VerifyNode --> End([Dossier Complete + SSE Event])
```

### 4. Claim-Level Citation Verification & Visual Provenance
1. **Atomic Claim Splitting:** Synthesized answers are decomposed into atomic testable claims using regex sentence tokenization.
2. **Alignment & Veracity Scoring:** Claim-level citation verification combines bi-encoder semantic cosine similarity, lexical token overlap, and numerical consistency heuristics to assess whether generated claims are supported by retrieved evidence (distinct from Cross-Encoder retrieval reranking).
3. **Veracity Classification & Grounding Score:** Claims with score $\ge 0.50$ are marked `supported` ($1.0$ weight); claims with intermediate score ($0.30 \le \text{score} < 0.50$) are marked `partially supported` ($0.5$ weight); ungrounded claims ($< 0.30$) are marked `unsupported` ($0.0$ weight). Unverified claims are excluded from the denominator; when no evaluated claims exist, the score is `None`. The Grounding Score is an evidence corroboration metric measuring passage corroboration, not a statistical probability of truth.
4. **Visual PDF Viewer (Research Workspace):** In the Autonomous Research workspace, clicking a citation trigger opens the target PDF in a dual-pane modal, jumps directly to the cited page, and renders active highlights derived from the PDF.js text layer (interactive chat displays static citation badges).

### 5. Defensive Prompt-Injection Isolation
All external documents and web evidence are interpolated into structured boundary tags:
`<untrusted_document_context>` and `<untrusted_evidence>`.
To prevent adversarial breakout attacks (where malicious text contains closing `</untrusted_document_context>` tags), the `SafePromptStr` class sanitizes all interpolated parameters by escaping structural XML tags into safe HTML entities.

---

## 📊 RAG Evaluation & Benchmarking

ResearchIQ includes an automated empirical evaluation benchmark (`backend/tests/test_rag_evaluation.py`) executing against a curated 16-sample golden dataset (`backend/tests/fixtures/eval_dataset.json`), paired with a live ChromaDB retrieval benchmark (`backend/tests/test_chromadb_retrieval_benchmark.py`):

| Evaluation Metric | Target Benchmark | Achieved Test Score | Assessment |
| :--- | :--- | :--- | :--- |
| **Hit Rate@K** | $\ge 0.85$ | **1.00 (100%)** | Top-$K$ candidate chunks contain ground-truth context. |
| **Mean Reciprocal Rank (MRR)** | $\ge 0.75$ | **1.000** | Ground-truth context consistently ranks at index 1 (achieved on a controlled synthetic technical retrieval benchmark consisting of 4 queries and 6 chunks). |
| **Precision@1** | $\ge 0.80$ | **1.000** | Top candidate is the exact target answer passage (achieved on a controlled synthetic technical retrieval benchmark consisting of 4 queries and 6 chunks). |
| **Generation Faithfulness** | $\ge 0.80$ | **High Alignment** | Synthesized claims supported by provided evidence context. |
| **Citation Attribution** | $\ge 0.90$ | **1.00 (100%)** | Extracted citations correctly match document ID and page index. |

> [!NOTE]
> **Controlled Benchmark Corpus:** These evaluation scores validate the deterministic scoring algorithms, vector similarity, and metric pipelines against a controlled technical corpus (e.g. ChromaDB benchmark: 4 queries, 6 chunks). They demonstrate architectural correctness under standardized testing conditions.

---

## 🛠️ Technology Stack

| Domain | Technology / Library | Version | Role in Architecture |
| :--- | :--- | :--- | :--- |
| **Backend Framework** | Python / FastAPI | 3.12 / 0.115 | Asynchronous REST and SSE streaming API |
| **Relational Database** | SQLAlchemy / SQLite | 2.0 / WAL | Relational metadata with Write-Ahead Logging |
| **Vector Store** | ChromaDB | 0.5.x | User-isolated persistent dense vector storage |
| **Embeddings** | HuggingFace `all-MiniLM-L6-v2` | 384-dim | Pure offline sentence transformers (zero API cost) |
| **Neural Reranking** | `cross-encoder/ms-marco-MiniLM-L-6-v2` | HuggingFace | Cross-attention query-passage relevance scoring |
| **Agent Workflow** | LangGraph / LangChain Core | 0.2.x | Multi-step agentic graph orchestration |
| **PDF Processing** | `pypdf` / PyTesseract | Native | Text extraction with OCR fallback for scanned PDFs (included in Docker; host optional) |
| **Frontend UI** | React 18 / Vite / Tailwind CSS | 18.3 / 5.4 | Single Page Application with Lucide icons |
| **PDF Viewer Engine** | `pdfjs-dist` | 4.x | Canvas-based PDF rendering with text bounding-box highlights |
| **Report Generation** | ReportLab / `python-docx` | Native | Publication-ready PDF, Word, and Markdown dossier export |
| **E2E Testing** | Playwright | 1.48+ | Chromium-based headless end-to-end user journeys |
| **Deployment** | Docker / Docker Compose / NGINX | 29+ / Alpine | Production containerization, non-root users, reverse proxy |

---

## 🖼️ Application UI Walkthrough

### 1. Public Landing Page & Onboarding
ResearchIQ features a modern, responsive user interface styled with Tailwind CSS and Lucide icons, providing immediate clarity on core agentic workflows.

![ResearchIQ Landing Page](docs/screenshots/01_landing_page.png)

### 2. User Authentication & Access Control
Secure JWT token-based authentication interface with bcrypt password hashing (72-byte safe UTF-8 representation) and tenant identity binding.

| Login Interface | Account Registration |
|:---:|:---:|
| ![User Login](docs/screenshots/02_login_interface.png) | ![User Registration](docs/screenshots/03_signup_interface.png) |

### 3. Authenticated Workspace & Interactive PDF Deep-Linking
Once authenticated, researchers interact with a multi-pane split-screen workspace integrating real-time document status, agentic research chat, citation veracity verification badges, and canvas-based PDF text highlighting.

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ ResearchIQ Dashboard                                          [Upload PDF] [New Chat]   │
├──────────────────────────────────────┬─────────────────────────────────────────────────┤
│ Active Workspace Documents           │ Conversational Research Interface               │
│                                      │                                                 │
│ 📄 Q4_Financial_Report.pdf (Ready)   │ User: What was our operating margin in Q4?      │
│    Size: 2.4 MB · 18 Pages           │                                                 │
│ 📄 Clinical_Trial_Results.pdf (Ready)│ Assistant: Based on the Q4 Financial Report,    │
│    Size: 5.1 MB · 42 Pages           │ the operating margin expanded by 240 bps to     │
│ 📄 System_Architecture_Spec.pdf      │ 18.4% [Doc: Q4_Financial_Report.pdf, Page 6].   │
│    Size: 1.2 MB · 12 Pages           │                                                 │
│                                      │ ┌─────────────────────────────────────────────┐ │
│ Workspace Analytics                  │ │ 🛡️ Citation Veracity: 100.0% (Verified)      │ │
│ - 3 Documents Indexed                │ │ [Source: Q4_Financial_Report.pdf (Page 6)]  │ │
│ - 84 Dense Vector Chunks             │ └─────────────────────────────────────────────┘ │
├──────────────────────────────────────┴─────────────────────────────────────────────────┤
│ Interactive In-App PDF Viewer Modal (Direct Page Jump + Text Highlighting)             │
│                                                                                        │
│ [ < Page 6 of 18 > ]  [ Zoom: 125% ]  [ Status: Supported (100% Match) ]         [ X ] │
│ ┌────────────────────────────────────────────────────────────────────────────────────┐ │
│ │ ...operating income reached $42.8M, representing an operating margin of 18.4%      │ │
│ │ ┌────────────────────────────────────────────────────────────────────────────────┐ │ │
│ │ │ █ HIGHLIGHT: operating margin expanded by 240 bps to 18.4%                     │ │ │
│ │ └────────────────────────────────────────────────────────────────────────────────┘ │ │
│ │ driven by disciplined SG&A execution across core business units...                 │ │
│ └────────────────────────────────────────────────────────────────────────────────────┘ │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

> **Manual Screenshot Capture Instructions for Authenticated Views:**
> To capture high-resolution screenshots of the authenticated views for your portfolio:
> 1. Ensure Docker containers are running (`docker compose up -d`) and open `http://localhost/login` in your browser.
> 2. Register or log in with your credentials.
> 3. **Dashboard View (`/dashboard`):** Capture the active document list, workspace analytics cards, and PDF upload dropzone.
> 4. **Document Ingestion (`/documents`):** Upload a sample multi-page PDF (e.g. an earnings report or technical whitepaper) and capture the extraction status chips (`Processing` → `Ready`).
> 5. **Interactive PDF Viewer (`/research`):** In the Autonomous Research workspace, open a processed document in the dual-pane viewer. Select a cited claim to showcase the text-layer highlight overlay on the exact source page.
> 6. **Autonomous Agent Chat (`/chat`):** Ask a query to display retrieval context chips, citation veracity percentage, and cited quotes (interactive chat displays static citation badges; dual-pane in-app PDF viewing and highlighting is featured in the Autonomous Research workspace).
> 7. Save captured images into `docs/screenshots/` (e.g., `04_dashboard_view.png`, `05_pdf_viewer_highlight.png`, `06_agentic_chat.png`).

---

## 🐳 Docker Deployment

ResearchIQ is fully containerized using Docker Compose. The configuration uses multi-stage builds, non-root user execution (`appuser`), persistent named volumes, and a read-only bind mount for cached transformer models.

### Prerequisites
- Docker Desktop with WSL 2 backend (Windows) or Docker Engine 24+ (Linux/macOS)
- Locally cached Hugging Face models at `~/.cache/huggingface` (for 100% offline embedding operation)

### 1. Environment Configuration
Create a `.env` file in `backend/.env` (or copy `.env.example`).

> **Security Requirement:** You must generate your own cryptographically random JWT secret before starting the backend or building containers. Never use fallback strings or placeholder values in development or production.

Generate a secure 256-bit (64-character hex) key using Python's `secrets` module:
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```
Or in a Python session:
```python
import secrets
print(secrets.token_hex(32))
```

Place your generated secret key and LLM configuration directly into your local `backend/.env` file:
```dotenv
JWT_SECRET=<paste_your_generated_64_char_hex_secret_here>
LLM_API_KEY=your_openrouter_or_openai_api_key
LLM_MODEL=meta-llama/llama-3.3-70b-instruct:free
LLM_BASE_URL=https://openrouter.ai/api/v1
```

### 2. Build and Launch Containers
```powershell
# Build and start services in detached mode
docker compose --env-file backend/.env up -d --build

# Verify container health status
docker compose --env-file backend/.env ps
```

Expected output:
```text
NAME                                         STATUS                    PORTS
ai-research-document-agent-main-backend-1    Up (healthy)              0.0.0.0:8000->8000/tcp
ai-research-document-agent-main-frontend-1   Up (healthy)              0.0.0.0:80->80/tcp
```

### 3. Verify Health Endpoints
```bash
# NGINX reverse proxy & React SPA
curl -I http://localhost/

# NGINX reverse-proxied backend health
curl http://localhost/health
# Response: {"status":"healthy","database":"connected"}

# Direct backend health
curl http://localhost:8000/health
# Response: {"status":"healthy","database":"connected"}
```

---

## 💻 Local Developer Setup

If developing directly on the host machine without Docker:

### Prerequisites
- Python 3.12+
- Node.js 20+

### 1. Backend Setup
```bash
cd backend
python -m venv venv

# Windows:
.\venv\Scripts\activate
# Linux / macOS:
source venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Frontend Setup
```bash
cd frontend
npm install
npm run dev
# Accessible at http://localhost:5173
```

---

## 🧪 Testing & Quality Assurance

ResearchIQ enforces rigorous automated testing across unit, integration, benchmark, and browser end-to-end levels:

```bash
# 1. Complete backend test suite (279 tests: 277 passed, 2 skipped locally)
cd backend
python -m pytest tests -v

# 2. Phase 7 & 8 Security, Rate Limiter & Production Readiness suites
python -m pytest tests/test_phase7_security_hardening.py tests/test_phase8_production_readiness.py -v

# 3. Live ChromaDB dense vector & Cross-Encoder retrieval benchmark
python -m pytest tests/test_chromadb_retrieval_benchmark.py -v

# 4. Citation veracity and claim decomposition evaluation
python -m pytest tests/test_citation_verifier.py tests/test_phase6_citation_provenance.py -v

# 5. Export service tests (PDF, Word, Markdown)
python -m pytest tests/test_export_service.py -v

# 6. Frontend Vite production asset compilation
cd frontend
npm run build

# 7. Playwright End-to-End browser test suite (29 tests across 5 spec files - validates UI workflows via mocked API route interception; executed in CI on Linux)
cd frontend
node node_modules/@playwright/test/cli.js test --reporter=list
```

> **Local vs. CI Execution:** Backend tests run against an in-memory SQLite database configured in `backend/tests/conftest.py` (which also supplies a test-only `JWT_SECRET` when no local `.env` is present). In GitHub Actions (`.github/workflows/ci.yml`), the backend suite runs on `ubuntu-latest` with explicit CI environment variables, and the 29 Playwright E2E specs run against the Vite dev server on `ubuntu-latest`.

---

## 🔒 Security & Tenant Isolation

- **Cross-Tenant IDOR Protection:** Every document query, file retrieval, and research task enforces strict user ownership checks (`Document.user_id == current_user.id`). Unauthorized cross-tenant queries return `HTTP 403 Forbidden`.
- **Vector Store Isolation:** User vector collections are partitioned by user ID (`user_<user_id>`). Cross-tenant similarity searches return 0 chunks.
- **Prompt-Injection Sanitization (`SafePromptStr`):** All document excerpts and web evidence are interpolated into structural boundary tags (`<untrusted_document_context>`), with automated escaping of malicious delimiter breakout tags.
- **Sliding-Window Rate Limiting:** Enforces in-memory rate limiting across sensitive endpoints (`/login`, `/register`, `/upload`, `/research`) with trusted proxy IP validation (`RATE_LIMIT_TRUSTED_PROXIES`).
- **Defensive HTTP Headers & CSP:** Restrictive Content Security Policy (`default-src 'self'`, `object-src 'none'`, `frame-ancestors 'none'`, `worker-src 'self' blob:`), `X-Content-Type-Options: nosniff`, and `X-Frame-Options: DENY`.
- **File Upload Safeguards:** Enforces `%PDF-` magic-byte signature validation, extension validation, path normalization via `os.path.basename`, and 20MB file size limits.
- **Unprivileged Container Execution:** Docker backend operates under non-root user `appuser` (UID `10001`), and the host model cache is mounted with strict read-only (`:ro`) permissions.

---

## ⚠️ Known Limitations & Disclosure

In accordance with transparent engineering principles, the operational boundaries of Version 1 are clearly stated:

1. **Live External LLM Generation Gated:**
   - The application interfaces with external LLM providers via LangChain's `ChatOpenAI`. During baseline live testing, the configured free OpenRouter tier returned upstream `HTTP 429` (quota exhaustion).
   - In accordance with the project's strict zero-cost portfolio mandate, credit purchases and unvetted paid fallbacks are prohibited.
   - The complete RAG retrieval pipeline, offline vector generation, ChromaDB indexing, and citation verification are fully operational. Real live answer generation requires an active funded API key or a local inference server.
2. **Local Inference Compatibility:**
   - The application supports any OpenAI-compatible API. Users can connect local offline models (e.g., Ollama running `llama3.2:1b` on `http://host.docker.internal:11434/v1`) by setting `LLM_BASE_URL` in `.env` without changing backend code.
3. **Deployment Scope:**
   - Version 1 is qualified for local workstation and containerized Docker Desktop environments. No public cloud deployment is claimed.

---

## 💼 Resume-Ready Summary

### Project Bullet Points for AI Engineer / Generative AI Intern Applications:

- **Full-Stack Agentic Document Intelligence Platform:** Architected an enterprise-grade AI research assistant using FastAPI, React 18, LangGraph, and ChromaDB, enabling semantic retrieval, claim verification, and multi-format reporting.
- **Hybrid RAG & Cross-Encoder Reranking:** Engineered a multi-stage retrieval pipeline combining 384-dimensional dense vectors (`all-MiniLM-L6-v2`) with lexical n-gram token overlap, reranked via a cross-attention Cross-Encoder with circuit-breaker fallback.
- **Fact-Grounded Citation Verification & Visual Provenance:** Implemented automated claim-level citation verification combining bi-encoder semantic cosine similarity, lexical token overlap, and numerical consistency heuristics, paired with interactive in-app PDF page navigation and text-layer highlighting in the Autonomous Research workspace (interactive chat displays static citation badges).
- **Autonomous Multi-Agent Research Graph:** Built a cyclic LangGraph state machine supporting dynamic query decomposition, conditional routing (internal files vs. external web), parallel evidence synthesis, and Server-Sent Events (SSE) streaming.
- **Production Containerization & Security:** Deployed hardened multi-container Docker Compose architecture featuring non-root users, NGINX reverse proxy, offline model bind-mounting, sliding-window rate limiting, and cross-tenant vector isolation.
- **Comprehensive Quality Assurance:** Authored 279 automated backend tests (277 passed, 2 skipped locally where host OCR binaries or live OpenRouter credentials are absent) and 29 Playwright browser tests across 5 spec files (validating UI workflows via mocked API route interception), achieving MRR 1.000 and Precision@1 1.000 on a controlled synthetic technical retrieval benchmark consisting of 4 queries and 6 chunks.

> For detailed ATS-formatted variations, one-page resume formats, and impact metrics, see [docs/RESUME_PROJECT_ENTRY.md](docs/RESUME_PROJECT_ENTRY.md).

---

## 📚 Portfolio & Interview Resources

- 🎯 **[Project Demonstration Guide](docs/PROJECT_DEMO_GUIDE.md):** 2–3 minute demonstration script, architectural talking points, live walkthrough steps, and honest limitation disclosures.
- 📄 **[Resume Project Entry Guide](docs/RESUME_PROJECT_ENTRY.md):** ATS-friendly bullet points, impact metrics, technical stack breakdown, and a concise 3-bullet version tailored for single-page resumes.
- 🧠 **[Technical Interview Preparation Guide](docs/INTERVIEW_PREPARATION.md):** 22 core AI/RAG topics explained with simple analogies and engineering mechanics, 30s/1m/3m pitches, 20 interview Q&As, and 5 hard follow-ups.

---

## 📄 License

No explicit project license has currently been specified for this repository.

# 🔬 Enterprise AI Document Research Assistant

<div align="center">

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![LangGraph](https://img.shields.io/badge/LangGraph-0.2-FF6F00?logo=langchain&logoColor=white)
![MongoDB](https://img.shields.io/badge/MongoDB-Atlas-47A248?logo=mongodb&logoColor=white)
![ChromaDB](https://img.shields.io/badge/ChromaDB-Vector_Store-FF6B35)
![Tests](https://img.shields.io/badge/Tests-45%2F45_passing-brightgreen)
![License](https://img.shields.io/badge/License-MIT-blue)

**An end-to-end intelligent document analysis and autonomous research platform.**  
Upload PDFs → Index semantically → Query with citations → Summarize → Research autonomously.

[Features](#-features) · [Architecture](#-architecture) · [Quick Start](#-quick-start) · [API Reference](#-api-reference) · [Docker](#-docker-deployment) · [Tests](#-testing)

</div>

---

## ✨ Features

| Feature | Description |
|---|---|
| 📄 **PDF Upload & OCR** | Automated text extraction with automatic OCR fallback for scanned documents |
| 🔍 **Hybrid RAG Q&A** | 70% dense cosine + 30% lexical n-gram retrieval with deduplication and score thresholding |
| 📝 **Citation Verification** | Evidence-based claim verification with confidence scores per sentence (supported / partially supported / unsupported) |
| 🗺️ **Map-Reduce Summarization** | Batch summarization that handles documents far exceeding LLM context windows |
| 🔬 **LangGraph Research Agent** | Multi-step autonomous research with conditional routing, web search (Tavily), evidence aggregation, and hallucination guards |
| ⚡ **Real-Time SSE Streaming** | Token-by-token chat streaming and live research progress events via Server-Sent Events |
| 📊 **Document Comparison** | Cross-document comparative analysis identifying themes, discrepancies, and structural differences |
| 💬 **Conversation Memory** | Persistent multi-turn chat history linked to document workspaces |
| 📥 **Multi-Format Export** | One-click export of research dossiers to publication-quality PDF, Word (DOCX), and Markdown |
| 🔒 **Secure Authentication** | JWT (HS256) stateless auth with bcrypt password hashing and per-user data isolation |
| 🐳 **Docker Ready** | Backend and frontend Dockerfiles with `docker-compose.yml` for one-command deployment |

---

## 🏗️ Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│                    React 18 + Vite SPA (Port 5173)                   │
│  Pages: Auth | Dashboard | Documents | Chat | Research | Settings    │
│  Features: SSE Token Stream | Citation Drawer | Research Progress    │
└───────────────────────────┬──────────────────────────────────────────┘
                            │  HTTP / REST  +  SSE
                            ▼
┌──────────────────────────────────────────────────────────────────────┐
│                    FastAPI Backend (Port 8000)                        │
│  Routers: /api/auth  /api/documents  /api/chat  /api/research        │
│  Middleware: CORS | JWT Auth | Request Validation                    │
└──────────┬────────────────────────────────────────┬─────────────────┘
           │                                        │
    Metadata & Sessions                      Vectors & Embeddings
           │                                        │
┌──────────▼──────────┐              ┌──────────────▼──────────────────┐
│   MongoDB Atlas      │              │      ChromaDB (Local Persist)   │
│  users, documents,   │              │  Per-user collections           │
│  conversations,      │              │  all-MiniLM-L6-v2 384-dim       │
│  messages, research  │              │  Hybrid dense + lexical search  │
└──────────────────────┘              └─────────────────────────────────┘
           │                                        │
           └──────────────────┬─────────────────────┘
                              │
                    ┌─────────▼──────────┐
                    │    AI Subsystem     │
                    │                    │
                    │  • RAG Chain        │
                    │  • Citation Engine  │
                    │  • Summarizer       │
                    │  • LangGraph Agent  │
                    │  • OpenRouter LLM   │
                    └────────────────────┘
```

### RAG Pipeline

```
[PDF Upload]
    │
    ▼
[PyPDFLoader / OCR Fallback]  ──► page-level text + metadata
    │
    ▼
[RecursiveCharacterTextSplitter]  ──► 1000-char chunks, 200 overlap
    │
    ▼
[HuggingFace all-MiniLM-L6-v2]  ──► 384-dim embeddings (local, no API cost)
    │
    ▼
[ChromaDB per-user collection]  ──► indexed with doc_id + page metadata

─────────────────────────────────────────────────────────────

[User Query]
    │
    ▼
[Hybrid Retrieval]  ──► 70% dense cosine + 30% lexical n-gram, top-k=6
    │
    ▼
[Citation Verifier]  ──► claim-level evidence scoring
    │
    ▼
[OpenRouter LLM]  ──► grounded answer with in-text citations
    │
    ▼
[Response + verification]  ──► streamed token-by-token via SSE
```

### LangGraph Research Workflow

```
[analyze_query] → [route] ──┬──► [retrieve (ChromaDB)]
                             └──► [web_research (Tavily)]
                                         │
                              [collect_evidence]
                                         │
                                    [generate]
                                         │
                                    [verify] ──► insufficient? → [route]
                                         │
                                   [finalize]
                                         │
                                       END
```

---

## 🚀 Quick Start

### Prerequisites

| Requirement | Version | Link |
|---|---|---|
| Python | 3.12+ | [python.org](https://www.python.org/downloads/) |
| Node.js + npm | 18+ | [nodejs.org](https://nodejs.org/) |
| MongoDB Atlas | Free tier OK | [mongodb.com/atlas](https://www.mongodb.com/atlas) |
| OpenRouter API Key | — | [openrouter.ai/keys](https://openrouter.ai/keys) |
| Tavily API Key | Optional | [tavily.com](https://tavily.com/) |

---

### 1. Clone or Extract the Project

```powershell
cd C:\Projects
# If cloned from GitHub:
git clone https://github.com/your-username/ai-research-document-agent.git
cd ai-research-document-agent
```

---

### 2. Backend Setup

```powershell
cd backend

# Create virtual environment
python -m venv venv
.\venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
copy .env.example .env
# Edit backend\.env — set MONGO_URI, JWT_SECRET, LLM_API_KEY
notepad .env
```

**Required `.env` variables:**

```env
MONGO_URI=mongodb+srv://<user>:<pass>@cluster0.xxxxx.mongodb.net/research_agent
DATABASE_NAME=research_agent
JWT_SECRET=<generate with: python -c "import secrets; print(secrets.token_hex(32))">
LLM_API_KEY=sk-or-v1-<your-openrouter-key>
LLM_MODEL=meta-llama/llama-3.3-70b-instruct:free
LLM_BASE_URL=https://openrouter.ai/api/v1
CHROMA_PERSIST_DIRECTORY=./chroma_db
UPLOAD_DIRECTORY=./uploads
EMBEDDING_MODEL=all-MiniLM-L6-v2
CHUNK_SIZE=1000
CHUNK_OVERLAP=200
MAX_FILE_SIZE=20971520
TAVILY_API_KEY=
CORS_ORIGINS=http://localhost:5173,http://localhost:5174,http://localhost:3000
```

**Start the backend:**

```powershell
# From backend/ directory with venv active
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Verify: `http://localhost:8000/health` → `{"status": "healthy"}`  
Swagger docs: `http://localhost:8000/docs`

---

### 3. Frontend Setup

Open a **second terminal**:

```powershell
cd frontend

# Install dependencies
npm install

# Configure API URL (default is correct for local dev)
copy .env.example .env

# Start development server
npm run dev
```

Open: **`http://localhost:5173`**

---

## 📡 API Reference

> Full documentation: [`API_DOCUMENTATION.md`](API_DOCUMENTATION.md)

### Authentication

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/auth/register` | Register a new user |
| `POST` | `/api/auth/login` | Login → returns JWT token |
| `GET` | `/api/auth/me` | Get current user profile |

### Documents

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/documents/upload` | Upload and index a PDF |
| `GET` | `/api/documents` | List user's documents |
| `GET` | `/api/documents/{id}` | Get document metadata |
| `DELETE` | `/api/documents/{id}` | Delete document + vectors |
| `POST` | `/api/documents/{id}/summarize` | Generate map-reduce summary |
| `POST` | `/api/documents/compare` | Cross-document comparison |

### Chat (RAG Q&A)

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/chat/` | Single-turn RAG query with citations |
| `POST` | `/api/chat/stream` | **SSE** token-by-token streaming |
| `GET` | `/api/chat/conversations` | List conversation sessions |
| `GET` | `/api/chat/conversations/{id}` | Get conversation messages |
| `DELETE` | `/api/chat/conversations/{id}` | Delete conversation |

### Research Agent

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/research/` | Start LangGraph research task |
| `GET` | `/api/research/` | List research tasks |
| `GET` | `/api/research/{id}` | Get research results |
| `GET` | `/api/research/{id}/events` | **SSE** live step-by-step progress |
| `GET` | `/api/research/{id}/export` | **Export** dossier as PDF, DOCX, or Markdown |


### System

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Health + DB connectivity check |

---

## 🐳 Docker Deployment

```powershell
# From project root — builds and starts backend + frontend
docker-compose up --build
```

Services:
- Backend: `http://localhost:8000`
- Frontend: `http://localhost:80`

> See [`docker-compose.yml`](docker-compose.yml) for volume and env configuration.

---

## 🧪 Testing

```powershell
cd backend
.\venv\Scripts\pytest.exe -v
```

**Results: 45/45 passed**

| Test Module | Tests | Coverage |
|---|---|---|
| `test_auth_flow` | 2 | Registration, login, JWT |
| `test_auth_service` | 2 | Password hashing, token creation |
| `test_citation_verifier` | 4 | Claim splitting, cosine similarity, classification |
| `test_dependencies` | 5 | FastAPI dependency injection |
| `test_document_pipeline` | 1 | OCR fallback for scanned PDFs |
| `test_export_service` | 4 | Research report export to PDF, DOCX, and Markdown |
| `test_main_lifespan` | 2 | App startup/shutdown, route registration |
| `test_research_graph` | 5 | LangGraph compilation, routing, evidence, verify, finalize |
| `test_retriever_cleanup` | 4 | ChromaDB collection deletion, error handling |
| `test_retriever_hybrid` | 2 | Lexical overlap, hybrid ranking + deduplication |
| `test_settings_cors` | 3 | CORS origin parsing |
| `test_summarize_errors` | 5 | LLM error classification, HTTP status mapping |
| `test_validation` | 6 | ObjectId validation, error codes |


**Frontend build:**

```powershell
cd frontend
npm run build
# ✓ 1756 modules transformed — built in ~12s (0 errors)
```

---

## 📚 Documentation

| Document | Description |
|---|---|
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | Full system diagrams, RAG pipeline, LangGraph state machine, citation verification math |
| [`API_DOCUMENTATION.md`](API_DOCUMENTATION.md) | Complete REST and SSE API reference with schemas and event payloads |
| [`SETUP_GUIDE.md`](SETUP_GUIDE.md) | Windows PowerShell step-by-step setup, `.env` template, troubleshooting |
| [`PROJECT_PROGRESS.md`](PROJECT_PROGRESS.md) | Phase-by-phase build log and upgrade history |

---

## 🔐 Security Notes

- All secrets (`MONGO_URI`, `JWT_SECRET`, `LLM_API_KEY`) are loaded from `.env` which is excluded by `.gitignore`
- `JWT_SECRET` should be at least 64 hex characters: `python -c "import secrets; print(secrets.token_hex(32))"`
- Per-user ChromaDB collections ensure document isolation
- BSON ObjectId validation on all routes prevents injection

---

## 🛠️ Tech Stack

### Backend
| Component | Technology |
|---|---|
| API Framework | FastAPI + Uvicorn (ASGI) |
| Agent Orchestration | LangGraph 0.2 |
| LLM Framework | LangChain |
| Embeddings | HuggingFace `all-MiniLM-L6-v2` (local) |
| LLM Provider | OpenRouter API (ChatOpenAI interface) |
| Vector Store | ChromaDB (persistent local) |
| Database | MongoDB Atlas (async via Motor) |
| Auth | JWT HS256 + bcrypt |
| PDF Parsing | PyPDFLoader + pytesseract OCR fallback |
| Web Search | Tavily Search API (optional) |

### Frontend
| Component | Technology |
|---|---|
| Framework | React 18 |
| Build Tool | Vite |
| Styling | Tailwind CSS |
| Routing | React Router v6 |
| HTTP Client | Axios |
| Streaming | Fetch API + SSE |
| Icons | Lucide React |

---

## 🗺️ Roadmap

- [x] Hybrid dense + lexical retrieval
- [x] Evidence-based citation verification
- [x] SSE token streaming
- [x] LangGraph real-time progress events
- [x] OCR fallback for scanned PDFs
- [x] Docker deployment
- [ ] Embedded PDF viewer with cited-passage highlighting
- [ ] Collaborative multi-user workspaces with RBAC
- [ ] Export research dossiers to PDF / DOCX
- [ ] Cross-encoder reranking (Cohere / BGE Reranker)
- [ ] Redis-backed rate limiting and token quotas
- [ ] S3 / GCS cloud file storage

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

---

<div align="center">
Built with FastAPI · LangGraph · ChromaDB · React · OpenRouter
</div>

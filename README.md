# AI Research & Document Agent

An end-to-end intelligent document analysis and autonomous research platform. The system allows users to upload PDF documents, perform retrieval-augmented question answering (RAG) with source attribution, generate multi-document summaries, compare document contents, and execute agentic research workflows orchestrated by LangGraph.

---

## Project Overview

The **AI Research & Document Agent** bridges dense multi-page document archives with real-time research assistance. Users can upload complex academic, technical, or business PDFs, interrogate them using semantic search, generate concise map-reduce summaries, compare differences across revisions, and dispatch an autonomous research agent that synthesizes evidence from both indexed documents and external web sources.

---

## Features

- **PDF Upload and Processing**: Automated text extraction, hierarchical chunking, and vector indexing for uploaded documents.
- **RAG-Powered Q&A with Citations**: Semantic context retrieval matching queries against document segments with precise page and chunk citations.
- **Document Summarization**: Map-reduce summarization pipeline capable of distilling lengthy documents without context window exhaustion.
- **Document Comparison**: Cross-document comparative analysis identifying key themes, discrepancies, and structural differences.
- **LangGraph Research Agent**: Multi-step autonomous research workflow utilizing conditional routing, query analysis, evidence verification, and synthesis.
- **Conversation Memory**: Persistent multi-turn chat history linked to user sessions and specific document workspaces.
- **Secure Authentication**: JWT-based stateless authentication with password hashing (bcrypt).
- **Responsive Interface**: Clean, modern dashboard built with React, Vite, and Tailwind CSS.

---

## Architecture

The system uses a decoupled client-server architecture separating presentation, REST orchestration, persistent metadata storage, and high-performance vector search:

```
+-------------------------------------------------------------------+
|                        React Frontend (Vite)                      |
|             Responsive UI, Auth Context, Document Viewer          |
+---------------------------------+---------------------------------+
                                  |
                           HTTP / REST API
                                  |
+---------------------------------v---------------------------------+
|                        FastAPI Backend                            |
|        Route Handlers | Auth & JWT | Document & Chat Services     |
+-------------------+-----------------------------+-----------------+
                    |                             |
      Metadata & Conversations             Vectors & Embeddings
                    |                             |
+-------------------v-----------+   +-------------v-----------------+
|            MongoDB            |   |           ChromaDB            |
|   Users, Documents, Sessions  |   |    Document Chunks & Vectors  |
+-------------------------------+   +-------------------------------+
```

### Data & RAG Flow
1. **Document Ingestion**: Uploaded PDF files are parsed via `PyPDFLoader`, normalized, and split into overlapping text chunks using `RecursiveCharacterTextSplitter`.
2. **Vector Indexing**: Text chunks are embedded locally using HuggingFace Sentence Transformers (`all-MiniLM-L6-v2`) and stored in persistent ChromaDB collections.
3. **Retrieval & Generation**: Queries are embedded into the same vector space, top-$k$ relevant chunks are retrieved, and a prompt containing the context is dispatched to the LLM (via OpenRouter API) to generate grounded responses with citations.

### LangGraph Agent Flow
The research workflow evaluates query scope, decides whether internal document retrieval or external web search is needed, aggregates evidence, validates accuracy, and produces structured research briefs.

---

## Tech Stack

### Frontend
- **Framework**: React 18+ (SPA)
- **Build Tool**: Vite
- **Styling**: Tailwind CSS
- **Routing**: React Router v6
- **HTTP Client**: Axios
- **Icons**: Lucide React

### Backend & Orchestration
- **Framework**: FastAPI (Python 3.11+)
- **Server**: Uvicorn (ASGI)
- **Agent Orchestration**: LangGraph
- **LLM Framework**: LangChain
- **Embeddings**: HuggingFace Sentence Transformers (`all-MiniLM-L6-v2`, local execution)
- **LLM Provider**: OpenRouter API (`ChatOpenAI` interface, default `openai/gpt-4o-mini`)
- **Web Search**: Tavily Search API (optional integration for agentic web queries)

### Storage & Security
- **Primary Database**: MongoDB (async operations via `Motor`)
- **Vector Database**: ChromaDB (persistent local vector storage)
- **Authentication**: JWT (JSON Web Tokens) with `python-jose` / `pyjwt`
- **Password Hashing**: `passlib` with `bcrypt`

---

## Folder Structure

```
ai-research-agent/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config/settings.py
│   │   ├── database/mongodb.py
│   │   ├── models/ (user.py, document.py, conversation.py)
│   │   ├── schemas/ (auth.py, document.py, chat.py, research.py)
│   │   ├── services/ (auth_service.py, document_service.py, research_service.py)
│   │   ├── routes/ (auth.py, documents.py, chat.py, research.py)
│   │   ├── ai/ (llm.py, embeddings.py, retriever.py, prompts.py, rag_chain.py, graph.py)
│   │   └── utils/ (security.py, dependencies.py)
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── layouts/
│   │   ├── services/
│   │   └── context/
│   ├── package.json
│   └── .env.example
└── README.md
```

---

## Prerequisites

Before setting up the project, ensure you have the following installed on your system:

- **Python 3.11+**: [python.org](https://www.python.org/downloads/)
- **Node.js 18+ & npm**: [nodejs.org](https://nodejs.org/)
- **MongoDB Community Edition** running locally on port 27017, or a MongoDB Atlas connection string.
- **OpenRouter API Key**: Obtainable from [openrouter.ai](https://openrouter.ai/).
- *(Optional)* **Tavily API Key**: Obtainable from [tavily.com](https://tavily.com/) for external web research.

---

## Environment Variables

### Backend Configuration (`backend/.env`)

Create a `.env` file inside the `backend/` directory based on `backend/.env.example`:

```env
MONGO_URI=mongodb://localhost:27017
DATABASE_NAME=research_agent
JWT_SECRET=change_this_to_a_random_secret_key
LLM_API_KEY=your_openrouter_api_key
LLM_MODEL=openai/gpt-4o-mini
LLM_BASE_URL=https://openrouter.ai/api/v1
CHROMA_PERSIST_DIRECTORY=./chroma_db
UPLOAD_DIRECTORY=./uploads
EMBEDDING_MODEL=all-MiniLM-L6-v2
TAVILY_API_KEY=
```

### Frontend Configuration (`frontend/.env`)

Create a `.env` file inside the `frontend/` directory based on `frontend/.env.example`:

```env
VITE_API_URL=http://localhost:8000
```

---

## Setup (Windows)

### 1. MongoDB Setup

Ensure MongoDB is installed and the database service is running:

```powershell
# Verify MongoDB service status or launch mongosh
mongosh
```

### 2. Backend Setup

```powershell
# Navigate to the backend folder
cd backend

# Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Create environment configuration
copy .env.example .env

# Open and edit .env to configure your LLM_API_KEY and secrets
# Start the FastAPI development server
uvicorn app.main:app --reload
```

The FastAPI backend will start at: `http://localhost:8000`
Interactive Swagger documentation is available at: `http://localhost:8000/docs`

### 3. Frontend Setup

Open a separate terminal:

```powershell
# Navigate to the frontend folder
cd frontend

# Install package dependencies
npm install

# Create environment configuration
copy .env.example .env

# Start the Vite development server
npm run dev
```

The frontend application will start at: `http://localhost:5173`

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/auth/register` | Register a new user account |
| `POST` | `/api/auth/login` | Authenticate user and return JWT access token |
| `GET` | `/api/auth/me` | Retrieve profile information for the authenticated user |
| `POST` | `/api/auth/logout` | Invalidate current session |
| `POST` | `/api/documents/upload` | Upload and process a new PDF document |
| `GET` | `/api/documents` | List all uploaded documents for the user |
| `GET` | `/api/documents/:id` | Fetch metadata and status for a specific document |
| `DELETE` | `/api/documents/:id` | Remove document file, metadata, and associated ChromaDB vectors |
| `POST` | `/api/documents/:id/summarize` | Generate an abstractive summary of the document |
| `POST` | `/api/documents/compare` | Run comparative analysis between two or more documents |
| `POST` | `/api/chat` | Submit a chat query with conversation context and RAG retrieval |
| `GET` | `/api/chat/conversations` | List conversation histories for the authenticated user |
| `GET` | `/api/chat/conversations/:id` | Retrieve messages for a specific conversation session |
| `DELETE` | `/api/chat/conversations/:id` | Delete a conversation session |
| `POST` | `/api/research` | Initialize an agentic research task across documents/web |
| `GET` | `/api/research` | List historical research tasks and statuses |
| `GET` | `/api/research/:id` | Fetch results and synthesized report for a research task |
| `GET` | `/health` | Application health check endpoint |

---

## RAG Architecture

The Retrieval-Augmented Generation (RAG) pipeline handles both the offline ingestion stage and the online query stage:

```
[Ingestion Pipeline]
  [PDF File]
       │
       ▼
 [PyPDFLoader]  ──────────► Extracts text content with page-level metadata
       │
       ▼
 [RecursiveCharacterTextSplitter] ──► Chunks text (e.g., 1000 chars, 200 overlap)
       │
       ▼
 [HuggingFace Embeddings] ──────────► Encodes text chunks with all-MiniLM-L6-v2
       │
       ▼
  [ChromaDB]    ──────────► Indexes vectors with document IDs & page metadata

-----------------------------------------------------------------------------

[Query & Generation Pipeline]
  [User Query]
       │
       ▼
 [Query Embedding] ───────► Encoded via same HuggingFace model
       │
       ▼
 [Similarity Search] ─────► ChromaDB retrieves top-k matching chunks
       │
       ▼
[Context Injection] ─────► Combines query, conversation history, and cited chunks
       │
       ▼
   [LLM Engine]  ────────► OpenRouter API (ChatOpenAI) processes structured prompt
       │
       ▼
 [Answer + Citations] ───► Grounded answer returned with page and section references
```

---

## LangGraph Research Workflow

Complex research tasks are orchestrated as a directed cyclic graph with state validation and conditional routing:

```
                     +-------------------+
                     |   analyze_query   |
                     +---------+---------+
                               |
                               v
                       +-------+-------+
                       |     route     |
                       +-------+-------+
                               |
            +------------------+------------------+
            |                                     |
            v                                     v
   +-----------------+                   +-----------------+
   |    retrieve     |                   |  web_research   |
   | (Vector Store)  |                   | (Tavily Engine) |
   +--------+--------+                   +--------+--------+
            |                                     |
            +------------------+------------------+
                               |
                               v
                    +----------+----------+
                    |   collect_evidence  |
                    +----------+----------+
                               |
                               v
                    +----------+----------+
                    |      generate       |
                    +----------+----------+
                               |
                               v
                    +----------+----------+
                    |       verify        |
                    +----------+----------+
                               |
                 [Sufficient & Grounded?]
                       /               \
                    Yes                 No (Refine Query)
                     /                   \
                    v                     v
          +---------+---------+    +------+------+
          |     finalize      |    |    route    |
          +---------+---------+    +-------------+
                    |
                   END
```

### Graph Node Responsibilities
1. **`analyze_query`**: Extracts core research intents, sub-questions, and domain constraints from the input prompt.
2. **`route`**: Conditionally delegates execution to local document retrieval, external web research, or both based on information availability.
3. **`retrieve` / `web_research`**: Fetches semantically matched document snippets from ChromaDB and relevant web evidence via Tavily.
4. **`collect_evidence`**: Deduplicates, normalizes, and ranks collected passages by relevance.
5. **`generate`**: Drafts a comprehensive synthesis report addressing each sub-question.
6. **`verify`**: Evaluates hallucination markers, verifies source attribution, and checks whether all research criteria were satisfied. If gaps exist, loops back for additional evidence.
7. **`finalize`**: Formats the final research dossier with executive summary, detailed findings, and reference citations.

---

## Future Improvements

- **Cloud File Storage**: Transition from local disk storage (`./uploads`) to AWS S3, Google Cloud Storage, or MinIO.
- **Real-Time Streaming**: Implement Server-Sent Events (SSE) or WebSockets for streaming LLM generation token-by-token.
- **Embedded Document Viewer**: In-browser PDF rendering with direct highlighting of cited passages.
- **Collaborative Workspaces**: Multi-user shared collections, annotation sharing, and role-based access controls.
- **Export Formats**: One-click export of research dossiers to PDF, DOCX, and Markdown with embedded bibliography.
- **Advanced Embeddings & Reranking**: Integration of domain-adapted embedding models and cross-encoder rerankers (e.g., Cohere or BGE Reranker).
- **Rate Limiting & Cost Control**: Per-user token quotas and API rate limiting via Redis.

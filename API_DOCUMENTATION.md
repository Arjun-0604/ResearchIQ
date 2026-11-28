# API Reference Documentation — Enterprise AI Document Research Assistant

Base URL: `http://localhost:8000`  
Interactive Swagger UI: `http://localhost:8000/docs`  
ReDoc: `http://localhost:8000/redoc`

---

## Complete API Endpoint Summary (30 Active Endpoints)

| # | Group | Method | Path | Authentication | Description |
|:---:|:---|:---:|:---|:---:|:---|
| 1 | Health | `GET` | `/health` | None | Operational status and database reachability |
| 2 | Auth | `POST` | `/api/auth/register` | None | Create new user account (bcrypt password hashing) |
| 3 | Auth | `POST` | `/api/auth/login` | None | Authenticate user credentials and issue Bearer JWT |
| 4 | Auth | `GET` | `/api/auth/me` | Bearer JWT | Retrieve currently authenticated user profile |
| 5 | Auth | `POST` | `/api/auth/logout` | Optional | Acknowledge client session termination |
| 6 | Auth | `PUT` | `/api/auth/profile` | Bearer JWT | Update authenticated user profile attributes (name) |
| 7 | Auth | `PUT` | `/api/auth/change-password` | Bearer JWT | Update password with current password verification |
| 8 | Auth | `DELETE` | `/api/auth/account` | Bearer JWT | Delete account and cascade purge disk, DB, and ChromaDB data |
| 9 | Auth | `GET` | `/api/auth/settings` | Bearer JWT | Retrieve user model preference and temperature settings |
| 10 | Auth | `PUT` | `/api/auth/settings` | Bearer JWT | Update user model preference and temperature settings |
| 11 | Documents | `POST` | `/api/documents/upload` | Bearer JWT | Upload and ingest PDF document into vector store |
| 12 | Documents | `GET` | `/api/documents/` | Bearer JWT | List all uploaded documents for the user with optional search |
| 13 | Documents | `GET` | `/api/documents/stats` | Bearer JWT | Retrieve document, conversation, message, and task count stats |
| 14 | Documents | `GET` | `/api/documents/{document_id}` | Bearer JWT | Retrieve metadata and processing status for a single document |
| 15 | Documents | `GET` | `/api/documents/{document_id}/file` | Bearer JWT | Stream PDF binary with HTTP 206 Partial Content (Range) support |
| 16 | Documents | `DELETE` | `/api/documents/{document_id}` | Bearer JWT | Delete document, disk file, and associated ChromaDB vectors |
| 17 | Documents | `POST` | `/api/documents/{document_id}/summarize` | Bearer JWT | Generate hierarchical map-reduce executive summary |
| 18 | Documents | `POST` | `/api/documents/compare` | Bearer JWT | Multi-document comparative theme and divergence analysis |
| 19 | Chat | `POST` | `/api/chat/` | Bearer JWT | Synchronous multi-turn RAG question answering with verification |
| 20 | Chat | `POST` | `/api/chat/stream` | Bearer JWT | Real-time SSE token stream with citation and veracity events |
| 21 | Chat | `GET` | `/api/chat/conversations` | Bearer JWT | List all conversation threads owned by the user |
| 22 | Chat | `GET` | `/api/chat/conversations/{conversation_id}` | Bearer JWT | Retrieve conversation thread with full chronological message history |
| 23 | Chat | `PUT` | `/api/chat/conversations/{conversation_id}` | Bearer JWT | Rename conversation title |
| 24 | Chat | `DELETE` | `/api/chat/conversations/{conversation_id}` | Bearer JWT | Delete conversation thread and cascading message history |
| 25 | Research | `POST` | `/api/research/` | Bearer JWT | Dispatch asynchronous LangGraph multi-agent research workflow |
| 26 | Research | `GET` | `/api/research/` | Bearer JWT | List all autonomous research tasks for the user |
| 27 | Research | `GET` | `/api/research/{research_id}` | Bearer JWT | Retrieve detailed status, steps, synthesis, and task results |
| 28 | Research | `POST` | `/api/research/{research_id}/cancel` | Bearer JWT | Explicitly cancel an active background research task |
| 29 | Research | `GET` | `/api/research/{research_id}/events` | Bearer JWT | SSE stream delivering real-time agent execution node progress |
| 30 | Research | `GET` | `/api/research/{research_id}/export` | Bearer JWT | Export synthesized research dossier (PDF, DOCX, Markdown) |

---

## 1. System Health

### `GET /health`
Returns system operational status and database reachability.
- **Authentication**: None
- **Response `200 OK`**:
  ```json
  {
    "status": "healthy",
    "database": "connected"
  }
  ```
- **Error Responses**:
  - `500 Internal Server Error`: Unhandled application exception or database engine failure (`status: "degraded"`, `database: "disconnected"`).

---

## 2. Authentication (`/api/auth`)

### `POST /api/auth/register`
Creates a new user account with bcrypt password hashing (72-byte safe UTF-8 representation).
- **Authentication**: None
- **Request Body Schema** (`RegisterRequest`):
  ```json
  {
    "name": "Alex Mercer",
    "email": "alex@example.com",
    "password": "StrongPassword123!"
  }
  ```
  - `name`: string (required)
  - `email`: string (required, valid email address; automatically normalized to lowercase and trimmed)
  - `password`: string (required, minimum 8 characters; UTF-8 byte length must not exceed 72 bytes)
- **Response `200 OK`**:
  ```json
  {
    "id": "6ae74690bc1b4a6b39574754",
    "name": "Alex Mercer",
    "email": "alex@example.com",
    "created_at": "2026-11-01T20:00:00Z"
  }
  ```
- **Error Responses**:
  - `400 Bad Request`: `{"detail": "Email already registered"}`
  - `422 Unprocessable Entity`: Validation failure (e.g. password shorter than 8 characters, password exceeds 72 UTF-8 bytes, or malformed email).

### `POST /api/auth/login`
Authenticates user credentials and returns a Bearer JWT token.
- **Authentication**: None
- **Request Body Schema** (`LoginRequest`):
  ```json
  {
    "email": "alex@example.com",
    "password": "StrongPassword123!"
  }
  ```
  - `email`: string (required, valid email address)
  - `password`: string (required)
- **Response `200 OK`**:
  ```json
  {
    "access_token": "eyJhbGciOiJIUzI1NiIs...",
    "token_type": "bearer",
    "user": {
      "id": "6ae74690bc1b4a6b39574754",
      "name": "Alex Mercer",
      "email": "alex@example.com",
      "created_at": "2026-11-01T20:00:00Z"
    }
  }
  ```
- **Error Responses**:
  - `401 Unauthorized`: `{"detail": "Invalid email or password"}`
  - `422 Unprocessable Entity`: Invalid request schema format.

### `GET /api/auth/me`
Returns the currently authenticated user's profile.
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Response `200 OK`**:
  ```json
  {
    "id": "6ae74690bc1b4a6b39574754",
    "name": "Alex Mercer",
    "email": "alex@example.com",
    "created_at": "2026-11-01T20:00:00Z"
  }
  ```
- **Error Responses**:
  - `401 Unauthorized`: `{"detail": "Could not validate credentials"}`

### `POST /api/auth/logout`
Acknowledges client session termination. Because JWT authentication is stateless, clients discard local token storage upon calling this endpoint.
- **Authentication**: Optional
- **Request Body**: None
- **Response `200 OK`**:
  ```json
  {
    "message": "Logged out"
  }
  ```

### `PUT /api/auth/profile`
Updates profile information for the authenticated user.
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Request Body Schema** (`UpdateProfileRequest`):
  ```json
  {
    "name": "Alex Mercer Updated"
  }
  ```
  - `name`: string | null (optional)
- **Response `200 OK`**:
  ```json
  {
    "id": "6ae74690bc1b4a6b39574754",
    "name": "Alex Mercer Updated",
    "email": "alex@example.com",
    "created_at": "2026-11-01T20:00:00Z"
  }
  ```
- **Error Responses**:
  - `401 Unauthorized`: `{"detail": "Could not validate credentials"}`
  - `404 Not Found`: `{"detail": "User not found"}`

### `PUT /api/auth/change-password`
Updates the authenticated user's password after verifying the existing password against stored bcrypt hashes.
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Request Body Schema** (`ChangePasswordRequest`):
  ```json
  {
    "current_password": "CurrentPassword123!",
    "new_password": "NewStrongPassword456!"
  }
  ```
  - `current_password`: string (required)
  - `new_password`: string (required, minimum 8 characters, maximum 72 bytes UTF-8)
- **Response `200 OK`**:
  ```json
  {
    "message": "Password updated successfully"
  }
  ```
- **Error Responses**:
  - `400 Bad Request`: `{"detail": "Incorrect current password"}`
  - `401 Unauthorized`: `{"detail": "Could not validate credentials"}`
  - `422 Unprocessable Entity`: New password validation error (< 8 chars or > 72 bytes).

### `DELETE /api/auth/account`
Permanently deletes the authenticated user's account with complete cascading cleanup:
1. Removes all uploaded physical PDF files from disk storage (`UPLOAD_DIRECTORY`).
2. Deletes the user's isolated ChromaDB vector collection (`user_{user_id}`) and embeddings.
3. Cascades deletion to all database records (`documents`, `conversations`, `messages`, `research_tasks`, `usage_telemetry`).
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Request Body**: None
- **Response `200 OK`**:
  ```json
  {
    "message": "Account deleted successfully"
  }
  ```
- **Error Responses**:
  - `401 Unauthorized`: `{"detail": "Could not validate credentials"}`
  - `404 Not Found`: `{"detail": "User not found"}`

### `GET /api/auth/settings`
Retrieves the persistent AI model preferences and generation settings for the authenticated user.
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Request Body**: None
- **Response `200 OK`**:
  ```json
  {
    "default_model": "openai/gpt-4o-mini",
    "default_temperature": 0.3
  }
  ```
- **Error Responses**:
  - `401 Unauthorized`: `{"detail": "Could not validate credentials"}`

### `PUT /api/auth/settings`
Updates the persistent AI model preferences and generation settings for the authenticated user with model whitelist and temperature validation (`0.0 <= temperature <= 1.0`).
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Request Body** (`UserSettingsUpdateRequest`):
  ```json
  {
    "default_model": "openai/gpt-4o-mini",
    "default_temperature": 0.5
  }
  ```
- **Response `200 OK`**:
  ```json
  {
    "default_model": "openai/gpt-4o-mini",
    "default_temperature": 0.5
  }
  ```
- **Error Responses**:
  - `400 Bad Request`: Invalid model name or temperature out of range `[0.0, 1.0]`
  - `401 Unauthorized`: `{"detail": "Could not validate credentials"}`

---

## 3. Documents (`/api/documents`)

### `POST /api/documents/upload`
Uploads and queues a multi-page PDF document for asynchronous text extraction, OCR fallback evaluation, recursive chunking, and ChromaDB vector indexing.
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Headers**: `Content-Type: multipart/form-data`
- **Form Data**:
  - `file`: binary (must have `.pdf` extension, `%PDF` magic bytes, size $\le$ 20 MB)
- **Response `200 OK`**:
  ```json
  {
    "id": "6ae74690bc1b4a6b39574754",
    "user_id": "user_id_hex",
    "filename": "uuid_paper.pdf",
    "original_filename": "paper.pdf",
    "file_size": 1048576,
    "page_count": 0,
    "status": "uploading",
    "summary": null,
    "created_at": "2026-11-01T20:00:00Z",
    "updated_at": "2026-11-01T20:00:00Z"
  }
  ```
- **Error Responses**:
  - `400 Bad Request`:
    - `{"detail": "Only PDF files are supported"}`
    - `{"detail": "Uploaded file is empty or corrupted"}`
    - `{"detail": "Invalid PDF format: missing %PDF header signature"}`
    - `{"detail": "File too large"}`
  - `401 Unauthorized`: Missing or invalid Bearer token.

### `GET /api/documents/`
Lists all uploaded documents belonging to the authenticated user, ordered by creation date descending.
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Query Parameters**:
  - `search`: string (optional, case-insensitive substring search matching `original_filename`)
- **Response `200 OK`**:
  ```json
  [
    {
      "id": "6ae74690bc1b4a6b39574754",
      "user_id": "user_id_hex",
      "filename": "uuid_paper.pdf",
      "original_filename": "paper.pdf",
      "file_size": 1048576,
      "page_count": 14,
      "status": "ready",
      "summary": null,
      "created_at": "2026-11-01T20:00:00Z",
      "updated_at": "2026-11-01T20:00:15Z"
    }
  ]
  ```
- **Error Responses**:
  - `401 Unauthorized`: Missing or invalid credentials.

### `GET /api/documents/stats`
Retrieves aggregate operational counts for the authenticated user across documents, conversation threads, chat messages, and research tasks.
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Response `200 OK`**:
  ```json
  {
    "documents": 12,
    "conversations": 5,
    "messages": 28,
    "research_tasks": 3
  }
  ```
- **Error Responses**:
  - `401 Unauthorized`: Missing or invalid credentials.

### `GET /api/documents/{document_id}`
Returns metadata, page count, and current ingestion status for a specific document.
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Path Parameters**:
  - `document_id`: string (hex/UUID document identifier)
- **Status Lifecycle Values**: `uploading` $\rightarrow$ `processing` $\rightarrow$ `chunking` $\rightarrow$ `embedding` $\rightarrow$ `ready` (or `failed`)
- **Response `200 OK`**:
  ```json
  {
    "id": "6ae74690bc1b4a6b39574754",
    "user_id": "user_id_hex",
    "filename": "uuid_paper.pdf",
    "original_filename": "paper.pdf",
    "file_size": 1048576,
    "page_count": 14,
    "status": "ready",
    "summary": null,
    "created_at": "2026-11-01T20:00:00Z",
    "updated_at": "2026-11-01T20:00:15Z"
  }
  ```
- **Error Responses**:
  - `400 Bad Request`: `{"detail": "Invalid document ID format: ..."}`
  - `401 Unauthorized`: Missing or invalid credentials.
  - `403 Forbidden`: `{"detail": "Forbidden"}` (cross-tenant access attempt).
  - `404 Not Found`: `{"detail": "Document not found"}`.

### `GET /api/documents/{document_id}/file`
Streams the binary PDF file from disk storage. Implements full RFC 7233 / RFC 9110 HTTP Range request handling for efficient, memory-bounded, page-by-page streaming directly to client PDF viewers (e.g., `pdfjs-dist`).
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Path Parameters**:
  - `document_id`: string
- **Request Headers**:
  - `Range`: string (optional, e.g. `bytes=0-1048575` or `bytes=1024-`)
- **Response `200 OK`** (Full Content) or **`206 Partial Content`** (Range Request):
  - `Content-Type`: `application/pdf`
  - `Accept-Ranges`: `bytes`
  - `Content-Range`: `bytes <start>-<end>/<total>` (when 206)
  - `Content-Length`: integer
  - `Content-Disposition`: `inline; filename="original_filename.pdf"`
- **Error Responses**:
  - `400 Bad Request`: Invalid document ID format.
  - `401 Unauthorized`: Missing or invalid credentials.
  - `403 Forbidden`: Cross-tenant access attempt.
  - `404 Not Found`: Document record or file on disk missing.
  - `416 Range Not Satisfiable`: Requested byte range outside total file bounds.

### `DELETE /api/documents/{document_id}`
Deletes a document record from the database, removes its physical file from disk storage, and purges all corresponding vectors and embeddings from ChromaDB.
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Path Parameters**:
  - `document_id`: string
- **Response `200 OK`**:
  ```json
  {
    "success": true
  }
  ```
- **Error Responses**:
  - `400 Bad Request`: Invalid document ID.
  - `401 Unauthorized`: Missing or invalid credentials.
  - `403 Forbidden`: Document owned by another tenant.
  - `404 Not Found`: Document not found.

### `POST /api/documents/{document_id}/summarize`
Generates a hierarchical map-reduce executive summary of the document using the LLM and caches the summary JSON on the document record.
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Path Parameters**:
  - `document_id`: string
- **Response `200 OK`**:
  ```json
  {
    "short_summary": "5-8 executive bullet points summarizing key findings...",
    "detailed_summary": {
      "abstract": "Core research objectives and context...",
      "problem": "Target problem domain and unresolved challenges...",
      "methodology": "Architectural and experimental approach...",
      "key_findings": "Empirical results and metrics achieved...",
      "key_facts_and_figures": "Specific numeric benchmarks and datasets...",
      "limitations": "Constrained assumptions and future directions...",
      "conclusion": "Final research synthesis..."
    },
    "topics": ["Deep Learning", "Transformers", "Neural Reranking"]
  }
  ```
- **Error Responses**:
  - `400 Bad Request`: Document contains no text chunks to summarize.
  - `401 Unauthorized`: Missing or invalid credentials.
  - `403 Forbidden`: Cross-tenant access attempt.
  - `404 Not Found`: Document not found.
  - `502 Bad Gateway`: Upstream LLM provider failure or quota exhaustion.

### `POST /api/documents/compare`
Executes an automated cross-document comparative analysis across two to five uploaded documents owned by the user, generating structured analysis across 10 analytical dimensions with untrusted prompt context isolation, deterministic evidence selection, multi-document citation verification, and persistent user LLM preferences.
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Request Body Schema** (`CompareRequest`):
  ```json
  {
    "document_ids": ["doc_id_1", "doc_id_2"]
  }
  ```
  - `document_ids`: array of strings (required, min 2, max 5 document IDs, duplicates rejected)
- **Response `200 OK`** (`ComparisonResponse`):
  ```json
  {
    "overview": "High-level cross-document comparative analysis...",
    "research_problem": "Target research questions and domain problems addressed...",
    "methodology_comparison": "Empirical and theoretical methodology synthesis...",
    "approach": "Architectural and systemic approaches evaluated...",
    "datasets": "Benchmark datasets, corpuses, and evaluation environments...",
    "results_comparison": "Quantitative and qualitative metric comparisons...",
    "similarities": [
      "Shared sequence transduction formulation",
      "Gradient-based compute graph optimization"
    ],
    "differences": [
      "Self-attention parallelization versus sequential recurrence",
      "Quadratic O(N^2) versus linear O(N) memory scaling"
    ],
    "contradictions_or_conflicts": [
      "Conflicting findings on long-context window scaling stability"
    ],
    "key_takeaways": "Core synthesis, architectural trade-offs, and future directions...",
    "documents": [
      {"id": "doc_id_1", "filename": "Paper_A.pdf", "page_count": 15},
      {"id": "doc_id_2", "filename": "Paper_B.pdf", "page_count": 12}
    ],
    "structured_similarities": [
      {
        "text": "Shared sequence transduction formulation across both architectures.",
        "verification_status": "supported",
        "claim_type": "comparative_analysis",
        "numerical_status": "not_applicable",
        "citations": [
          {
            "document_id": "doc_id_1",
            "document_name": "Paper_A.pdf",
            "page": 2,
            "chunk_id": "doc_id_1_1",
            "evidence_excerpt": "Both models formulate sequence transduction via encoder-decoder...",
            "passage_text": "Both models formulate sequence transduction via encoder-decoder layers...",
            "anchor_phrase": "sequence transduction via encoder-decoder",
            "char_offset": {"start": 12, "end": 52},
            "confidence": 0.92,
            "status": "supported"
          }
        ],
        "explanation": "Directly supported by source evidence."
      }
    ],
    "structured_differences": [
      {
        "text": "The Transformer achieves 28.4 BLEU exceeding recurrent baselines by 2.0+ BLEU.",
        "verification_status": "supported",
        "claim_type": "reported_result",
        "numerical_status": "verified",
        "citations": [
          {
            "document_id": "doc_id_1",
            "document_name": "Paper_A.pdf",
            "page": 8,
            "chunk_id": "doc_id_1_7",
            "evidence_excerpt": "On English-to-German translation, the Transformer scores 28.4 BLEU...",
            "passage_text": "On English-to-German translation, the Transformer scores 28.4 BLEU outperforming all prior models.",
            "anchor_phrase": "scores 28.4 BLEU",
            "char_offset": {"start": 48, "end": 64},
            "confidence": 0.96,
            "status": "supported"
          }
        ],
        "explanation": "Directly supported by source evidence."
      }
    ],
    "structured_contradictions": [],
    "claims": [],
    "verification": {
      "total_claims": 2,
      "supported_claims": 2,
      "partially_supported_claims": 0,
      "unsupported_claims": 0,
      "grounding_score": 100.0
    }
  }
  ```
  - Note: All 10 legacy top-level keys (`overview`, `similarities`, etc.) remain fully populated for 100% backward compatibility. The structured claim fields (`structured_similarities`, `structured_differences`, `structured_contradictions`, `claims`, `verification`) provide verified visual provenance, confidence scores, and PDF page deep-linking coordinates.
- **Error Responses**:
  - `400 Bad Request`: Fewer than 2 document IDs, more than 5 document IDs, duplicate document IDs, or invalid ID format.
  - `401 Unauthorized`: Missing or invalid credentials.
  - `403 Forbidden`: One or more documents belong to another tenant.
  - `404 Not Found`: One or more document IDs not found.
  - `422 Unprocessable Entity`: Document is still processing (e.g. chunking/pending/failed) or contains no indexed ChromaDB chunks.
  - `502 Bad Gateway`: Upstream LLM provider failure, quota exhaustion, or failure to parse response into valid JSON.

---

## 4. Chat & Question Answering (`/api/chat`)

### `POST /api/chat/`
Standard JSON endpoint for multi-turn RAG question answering with automatic citation verification.
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Request Body Schema** (`ChatRequest`):
  ```json
  {
    "message": "What is the primary contribution of the paper?",
    "conversation_id": "optional_conv_id_hex",
    "document_ids": ["doc_id_1"]
  }
  ```
  - `message`: string (required)
  - `conversation_id`: string | null (optional; if omitted, a new conversation thread is automatically created)
  - `document_ids`: array of strings | null (optional; filters retrieval to the specified document subset)
- **Response `200 OK`**:
  ```json
  {
    "answer": "The authors introduce a novel transformer variant...",
    "sources": [
      {
        "document": "paper.pdf",
        "page": 3,
        "chunk_id": 4,
        "document_id": "doc_id_1",
        "passage_text": "Exact matching excerpt from the source chunk...",
        "relevance_score": 0.89
      }
    ],
    "verification": {
      "verified": true,
      "verification_score": 92.5,
      "total_claims": 4,
      "supported_claims": 3,
      "partially_supported_claims": 1,
      "unsupported_claims": 0,
      "claims": [
        {
          "claim": "The model reduces parameter count by 40%.",
          "status": "supported",
          "confidence": 0.94,
          "source": "paper.pdf",
          "page": 3
        }
      ]
    },
    "telemetry": {
      "provider": "openrouter",
      "model": "meta-llama/llama-3.3-70b-instruct:free",
      "prompt_tokens": 520,
      "completion_tokens": 128,
      "total_tokens": 648,
      "estimated_cost_usd": 0.0,
      "usage_source": "provider_reported"
    },
    "conversation_id": "conv_id_hex"
  }
  ```
- **Error Responses**:
  - `400 Bad Request`: Invalid document ID format.
  - `401 Unauthorized`: Missing or invalid credentials.
  - `403 Forbidden`: Conversation or document owned by another user.
  - `404 Not Found`: Conversation or document not found.
  - `502 Bad Gateway`: Upstream LLM provider failure.

### `POST /api/chat/stream`
Server-Sent Events (SSE) streaming endpoint for real-time token delivery, citation metadata, and veracity scoring.
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Headers**: `Accept: text/event-stream`
- **Request Body Schema** (`ChatRequest`): Same schema as `POST /api/chat/`
- **SSE Stream Protocol**:
  - `event: metadata`: `{"conversation_id": "conv_id", "sources": [...]}`
  - `event: token`: `{"content": "partial token string"}`
  - `event: verification`: `{"verified": true, "verification_score": 92.5, "claims": [...]}`
  - `event: done`: `{"status": "complete", "telemetry": {...}}`
  - `event: error`: `{"detail": "Error message", "status_code": 502}`
- **Error Responses**:
  - `400 Bad Request`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`.

### `GET /api/chat/conversations`
Lists all conversation sessions belonging to the authenticated user, ordered by last update time descending.
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Response `200 OK`**:
  ```json
  [
    {
      "id": "conv_id_hex",
      "user_id": "user_id_hex",
      "title": "What is the primary contribution...",
      "created_at": "2026-11-01T20:00:00Z",
      "updated_at": "2026-11-01T20:05:00Z"
    }
  ]
  ```
- **Error Responses**:
  - `401 Unauthorized`: Missing or invalid credentials.

### `GET /api/chat/conversations/{conversation_id}`
Retrieves a specific conversation session including its full chronological message history.
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Path Parameters**:
  - `conversation_id`: string
- **Response `200 OK`**:
  ```json
  {
    "id": "conv_id_hex",
    "user_id": "user_id_hex",
    "title": "What is the primary contribution...",
    "created_at": "2026-11-01T20:00:00Z",
    "updated_at": "2026-11-01T20:05:00Z",
    "messages": [
      {
        "id": "msg_id_1",
        "conversation_id": "conv_id_hex",
        "role": "user",
        "content": "What is the primary contribution of the paper?",
        "sources": [],
        "created_at": "2026-11-01T20:00:00Z"
      },
      {
        "id": "msg_id_2",
        "conversation_id": "conv_id_hex",
        "role": "assistant",
        "content": "The authors introduce a novel transformer variant...",
        "sources": [
          {
            "document": "paper.pdf",
            "page": 3,
            "chunk_id": 4,
            "document_id": "doc_id_1",
            "passage_text": "...",
            "relevance_score": 0.89
          }
        ],
        "created_at": "2026-11-01T20:00:05Z"
      }
    ]
  }
  ```
- **Error Responses**:
  - `400 Bad Request`: Invalid conversation ID format.
  - `401 Unauthorized`: Missing or invalid credentials.
  - `404 Not Found`: Conversation not found or belongs to another user.

### `PUT /api/chat/conversations/{conversation_id}`
Renames an existing conversation title.
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Path Parameters**:
  - `conversation_id`: string
- **Request Body Schema** (`RenameConversationRequest`):
  ```json
  {
    "title": "Transformer Architecture Comparison"
  }
  ```
  - `title`: string (required)
- **Response `200 OK`**:
  ```json
  {
    "success": true
  }
  ```
- **Error Responses**:
  - `400 Bad Request`: Invalid conversation ID format.
  - `401 Unauthorized`: Missing or invalid credentials.
  - `404 Not Found`: Conversation not found or belongs to another user.

### `DELETE /api/chat/conversations/{conversation_id}`
Deletes a conversation session and cascades deletion to all messages within the thread.
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Path Parameters**:
  - `conversation_id`: string
- **Response `200 OK`**:
  ```json
  {
    "success": true
  }
  ```
- **Error Responses**:
  - `400 Bad Request`: Invalid conversation ID format.
  - `401 Unauthorized`: Missing or invalid credentials.
  - `404 Not Found`: Conversation not found or belongs to another user.

---

## 5. Autonomous Research (`/api/research`)

### `POST /api/research/`
Dispatches a LangGraph multi-agent autonomous research state machine across local ChromaDB vector collections and external web APIs.
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Request Body Schema** (`ResearchRequest`):
  ```json
  {
    "question": "Compare modern retrieval strategies across the provided papers.",
    "document_ids": ["doc_1", "doc_2"],
    "mode": "documents"
  }
  ```
  - `question`: string (required)
  - `document_ids`: array of strings (optional, default `[]`)
  - `mode`: string (optional, default `"documents"`, allowed values: `"documents"`, `"deep"`)
- **Response `200 OK`**:
  ```json
  {
    "id": "task_id_hex",
    "user_id": "user_id_hex",
    "question": "Compare modern retrieval strategies across the provided papers.",
    "mode": "documents",
    "status": "running",
    "step_index": 0,
    "current_step": "Query received",
    "document_ids": ["doc_1", "doc_2"],
    "sub_questions": [],
    "document_results": [],
    "web_results": [],
    "final_answer": null,
    "citations": [],
    "result": null,
    "telemetry": {},
    "error": null,
    "created_at": "2026-11-01T20:00:00Z",
    "updated_at": "2026-11-01T20:00:00Z"
  }
  ```
- **Error Responses**:
  - `400 Bad Request`: Invalid document ID format or mode regex failure.
  - `401 Unauthorized`: Missing or invalid credentials.
  - `404 Not Found`: One or more document IDs not found or owned by another tenant.

### `GET /api/research/`
Lists all autonomous research tasks belonging to the authenticated user, ordered by creation date descending.
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Response `200 OK`**:
  ```json
  [
    {
      "id": "task_id_hex",
      "user_id": "user_id_hex",
      "question": "Compare modern retrieval strategies across the provided papers.",
      "mode": "documents",
      "status": "complete",
      "step_index": 7,
      "current_step": "Research complete",
      "document_ids": ["doc_1", "doc_2"],
      "created_at": "2026-11-01T20:00:00Z",
      "updated_at": "2026-11-01T20:02:15Z"
    }
  ]
  ```
- **Error Responses**:
  - `401 Unauthorized`: Missing or invalid credentials.

### `GET /api/research/{research_id}`
Returns complete execution state, decomposed sub-questions, agent results, final synthesized report, citations, and telemetry for a specific research task.
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Path Parameters**:
  - `research_id`: string
- **Response `200 OK`**:
  ```json
  {
    "id": "task_id_hex",
    "user_id": "user_id_hex",
    "question": "Compare modern retrieval strategies across the provided papers.",
    "mode": "documents",
    "status": "complete",
    "step_index": 7,
    "current_step": "Research complete",
    "document_ids": ["doc_1", "doc_2"],
    "sub_questions": [
      "What are dense semantic retrieval benchmarks?",
      "How does hybrid dense-lexical ranking compare?"
    ],
    "final_answer": "Comprehensive synthesis of retrieval strategies...",
    "citations": [
      {
        "source": "paper.pdf",
        "page": 4,
        "text": "Dense retrieval outperforms BM25 by 12% on NDCG@10..."
      }
    ],
    "result": {
      "executive_summary": "Summary...",
      "detailed_analysis": "Deep comparative breakdown...",
      "sources": [...]
    },
    "telemetry": {
      "provider": "openrouter",
      "model": "meta-llama/llama-3.3-70b-instruct:free",
      "prompt_tokens": 1200,
      "completion_tokens": 650,
      "total_tokens": 1850,
      "estimated_cost_usd": 0.0,
      "usage_source": "provider_reported"
    },
    "created_at": "2026-11-01T20:00:00Z",
    "updated_at": "2026-11-01T20:02:15Z"
  }
  ```
- **Error Responses**:
  - `400 Bad Request`: Invalid research task ID format.
  - `401 Unauthorized`: Missing or invalid credentials.
  - `403 Forbidden`: Research task owned by another tenant.
  - `404 Not Found`: `{"detail": "Research task not found"}`.

### `POST /api/research/{research_id}/cancel`
Explicitly cancels an active background LangGraph research task. Releases execution handles, cancels the underlying `asyncio.Task`, unregisters event queues, and marks the task status as `'cancelled'`.
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Path Parameters**:
  - `research_id`: string
- **Response `200 OK`**:
  ```json
  {
    "task_id": "task_id_hex",
    "status": "cancelled",
    "message": "Research task cancelled successfully"
  }
  ```
- **Error Responses**:
  - `400 Bad Request`: Invalid research task ID format.
  - `401 Unauthorized`: Missing or invalid credentials.
  - `403 Forbidden`: Research task owned by another tenant.
  - `404 Not Found`: Research task not found.

### `GET /api/research/{research_id}/events`
Server-Sent Events (SSE) streaming endpoint delivering real-time task progress as the LangGraph state machine moves through execution nodes.
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Path Parameters**:
  - `research_id`: string
- **SSE Event Stream Protocol**:
  - `event: progress`:
    - Step 1: `{"step_index": 1, "step_label": "Understanding question & query analysis", ...}`
    - Step 2: `{"step_index": 2, "step_label": "Searching vector store documents", ...}`
    - Step 3: `{"step_index": 3, "step_label": "Gathering cross-document & web evidence", ...}`
    - Step 4: `{"step_index": 4, "step_label": "Aggregating cross-source evidence", ...}`
    - Step 5: `{"step_index": 5, "step_label": "Synthesizing multi-agent insights", ...}`
    - Step 6: `{"step_index": 6, "step_label": "Checking citations & source veracity", ...}`
    - Step 7: `{"step_index": 7, "step_label": "Generating final structured research report", ...}`
  - `event: done`: `{"status": "complete"}` (or `{"status": "failed"}`)
  - `: ping\n\n`: Keep-alive heartbeat every 30 seconds.
- **Error Responses**:
  - `401 Unauthorized`, `403 Forbidden`, `404 Not Found`.

### `GET /api/research/{research_id}/export?format={pdf|docx|md}`
Exports a completed research dossier with executive summary, empirical findings, detailed synthesis, and full references.
- **Authentication**: Required (`Authorization: Bearer <token>`)
- **Path Parameters**:
  - `research_id`: string
- **Query Parameters**:
  - `format`: string (optional, default `"pdf"`, allowed: `"pdf"`, `"docx"`, `"md"`, `"markdown"`)
- **Response**: Binary file stream with `Content-Disposition: attachment; filename="Research_Report_<title>.<ext>"`
  - `pdf`: `application/pdf` formatted with ReportLab flowables
  - `docx`: `application/vnd.openxmlformats-officedocument.wordprocessingml.document`
  - `md`: `text/markdown; charset=utf-8` GitHub-flavored Markdown
- **Error Responses**:
  - `400 Bad Request`: Unsupported export format specified.
  - `401 Unauthorized`: Missing or invalid credentials.
  - `403 Forbidden`: Research task owned by another tenant.
  - `404 Not Found`: Research task not found.

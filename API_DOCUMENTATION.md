# API Reference Documentation — Enterprise AI Document Research Assistant

Base URL: `http://localhost:8000`  
Interactive Swagger UI: `http://localhost:8000/docs`  
ReDoc: `http://localhost:8000/redoc`

---

## 1. System Health

### `GET /health`
Returns system operational status and database reachability.

**Response `200 OK`**:
```json
{
  "status": "healthy",
  "database": "connected"
}
```

---

## 2. Authentication (`/api/auth`)

### `POST /api/auth/register`
Creates a new user account.
- **Body**:
  ```json
  {
    "name": "Alex Mercer",
    "email": "alex@example.com",
    "password": "StrongPassword123!"
  }
  ```
- **Response `200 OK`**:
  ```json
  {
    "id": "6ae74690bc1b4a6b39574754",
    "name": "Alex Mercer",
    "email": "alex@example.com",
    "created_at": "2026-11-01T20:00:00Z"
  }
  ```

### `POST /api/auth/login`
Authenticates user credentials and returns a Bearer JWT token.
- **Body**:
  ```json
  {
    "email": "alex@example.com",
    "password": "StrongPassword123!"
  }
  ```
- **Response `200 OK`**:
  ```json
  {
    "access_token": "eyJhbGciOiJIUzI1NiIs...",
    "token_type": "bearer",
    "user": {
      "id": "6ae74690bc1b4a6b39574754",
      "name": "Alex Mercer",
      "email": "alex@example.com"
    }
  }
  ```

### `GET /api/auth/me`
Returns the currently authenticated user's profile.
- **Headers**: `Authorization: Bearer <token>`

---

## 3. Documents (`/api/documents`)

### `POST /api/documents/upload`
Uploads and queues a PDF for background text extraction, chunking, and embedding generation.
- **Headers**: `Authorization: Bearer <token>`, `Content-Type: multipart/form-data`
- **Body**: `file`: Binary PDF
- **Response `200 OK`**:
  ```json
  {
    "id": "6ae74690bc1b4a6b39574754",
    "filename": "uuid_paper.pdf",
    "original_filename": "paper.pdf",
    "file_size": 1048576,
    "status": "uploading",
    "created_at": "2026-11-01T20:00:00Z"
  }
  ```

### `GET /api/documents/`
Lists all uploaded documents belonging to the authenticated user.
- **Query Params**: `search` (optional string)

### `GET /api/documents/{document_id}`
Returns status and metadata for a specific document.
- **Status values**: `uploading` -> `processing` -> `chunking` -> `embedding` -> `ready` (or `failed`)

### `POST /api/documents/{document_id}/summarize`
Generates a hierarchical map-reduce executive summary of the document.
- **Response `200 OK`**:
  ```json
  {
    "short_summary": "5-8 executive bullet points...",
    "detailed_summary": {
      "abstract": "...",
      "problem": "...",
      "methodology": "...",
      "key_findings": "...",
      "key_facts_and_figures": "...",
      "limitations": "...",
      "conclusion": "..."
    },
    "topics": ["Deep Learning", "Transformers"]
  }
  ```

---

## 4. Chat & Question Answering (`/api/chat`)

### `POST /api/chat/`
Standard JSON endpoint for multi-turn RAG question answering.
- **Headers**: `Authorization: Bearer <token>`
- **Body**:
  ```json
  {
    "message": "What is the primary contribution of the paper?",
    "conversation_id": "optional_conv_id",
    "document_ids": ["doc_id_1"]
  }
  ```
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
      "claims": [...]
    },
    "conversation_id": "conv_id"
  }
  ```

### `POST /api/chat/stream`
Server-Sent Events (SSE) streaming endpoint for real-time token delivery.
- **Headers**: `Authorization: Bearer <token>`, `Accept: text/event-stream`
- **Stream Events**:
  - `event: metadata`: `{"conversation_id": "...", "sources": [...]}`
  - `event: token`: `{"content": "chunk of text"}`
  - `event: verification`: `{"verified": true, "verification_score": 92.5, ...}`
  - `event: done`: `{"status": "complete"}`
  - `event: error`: `{"detail": "Error message", "status_code": 502}`

---

## 5. Autonomous Research (`/api/research`)

### `POST /api/research/`
Dispatches a LangGraph multi-agent research workflow.
- **Headers**: `Authorization: Bearer <token>`
- **Body**:
  ```json
  {
    "question": "Compare modern retrieval strategies across the provided papers.",
    "document_ids": ["doc_1", "doc_2"],
    "mode": "both"
  }
  ```
- **Response `200 OK`**:
  Returns task object with initial status `"running"`.

### `GET /api/research/{task_id}/events`
SSE stream delivering real-time progress events as the LangGraph state machine moves through nodes:
- `event: progress`: `{"step_index": 1, "step_label": "Understanding question & query analysis", ...}`
- `event: progress`: `{"step_index": 2, "step_label": "Searching vector store documents", ...}`
- `event: progress`: `{"step_index": 3, "step_label": "Gathering cross-document & web evidence", ...}`
- `event: progress`: `{"step_index": 5, "step_label": "Synthesizing multi-agent insights", ...}`
- `event: progress`: `{"step_index": 6, "step_label": "Checking citations & source veracity", ...}`
- `event: done`: `{"status": "complete", "result": {...}}`

### `GET /api/research/{task_id}/export?format={pdf|docx|md}`
Exports a completed research dossier with executive summary, empirical findings, detailed synthesis, and full references.
- **Headers**: `Authorization: Bearer <token>`
- **Query Parameter**: `format` (optional, default `pdf`): `pdf`, `docx`, or `md`
- **Response**: Binary stream with `Content-Disposition: attachment; filename="Research_Report_<title>.<ext>"`
  - `pdf`: `application/pdf` formatted with ReportLab flowables
  - `docx`: `application/vnd.openxmlformats-officedocument.wordprocessingml.document`
  - `md`: `text/markdown; charset=utf-8` GitHub-flavored Markdown



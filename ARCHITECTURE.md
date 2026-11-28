# Enterprise AI Document Research Assistant — System Architecture

## 1. System Overview

The **Enterprise AI Document Research Assistant** is a production-grade intelligent document interrogation and autonomous research platform. It combines dense semantic retrieval, hybrid lexical ranking, evidence-based citation verification, and a multi-agent LangGraph workflow.

```
+-----------------------------------------------------------------------------------------+
|                                  React 18 + Vite SPA                                    |
|   - Real-Time SSE Token Streaming & Animated Typing Feedback                            |
|   - Multi-Session Chat & Interactive Document Selector Pill Filter                      |
|   - Evidence-Based Citation Veracity Badges & Claim Inspection Drawer                   |
|   - Native Web Speech Voice Dictation (Microphone Input)                                |
|   - Markdown Rendering with Code Syntax Highlighting & LaTeX Math Support                |
+--------------------------------------------+--------------------------------------------+
                                             |  REST / SSE (Bearer JWT)
                                             v
+-----------------------------------------------------------------------------------------+
|                                    FastAPI Backend                                      |
|   - Middleware: Configurable CORS, Async Lifespan Lifecycle Manager                     |
|   - Security: JWT (HS256), Bcrypt (72-byte Safe Hashing), Unified ID Validation         |
|   - SSE Streaming Engine: Server-Sent Events with Client Disconnect & Timeout Guards    |
|   - OCR Fallback Engine: Graceful Scanned PDF Detection & Extraction                    |
+--------------------+-----------------------------------------------+--------------------+
                     |                                               |
                     v                                               v
+--------------------+-------------------+   +-----------------------+--------------------+
|        SQLite (Write-Ahead Log)        |   |                ChromaDB Vector Store       |
|  - Async SQLAlchemy + aiosqlite        |   |  - Persistent Storage (backend/chroma_db)  |
|  - Users, Document Metadata,           |   |  - Per-User Isolated Collections           |
|    Conversation Sessions, Messages,    |   |  - Embeddings: all-MiniLM-L6-v2 (Local HF) |
|    Research Tasks, UsageTelemetry      |   |  - Hybrid Re-Ranking (Dense + Lexical)     |
|  - PRAGMA journal_mode=WAL;            |   |  - Cross-Encoder Re-Ranking                |
+----------------------------------------+   +--------------------------------------------+
                     |                                               |
                     +-----------------------+-----------------------+
                                             |
                                             v
                     +-----------------------------------------------+
                     |                  AI Subsystem                 |
                     |  - RAG Chain: Grounded Generation + Citations |
                     |  - Citation Verifier: N-Gram & Cosine Match   |
                     |  - Summarizer: Batched Map-Reduce Pipeline    |
                     |  - LangGraph Multi-Agent Research Engine:     |
                     |    Query Routing -> Document Search ->        |
                     |    Web Search -> Evidence Aggregation ->      |
                     |    Claim Verification -> Final Brief          |
                     |  - Provider: OpenRouter API (ChatOpenAI)      |
                     +-----------------------------------------------+
```

---

## 2. Ingestion & RAG Pipeline Flow

1. **Document Upload**:
   - `POST /api/documents/upload` accepts standard multi-page PDFs up to 20 MB.
   - Enforces unique UUID prefixes to prevent filename collisions and path traversal.
2. **Text Extraction & OCR Fallback**:
   - Primary: Fast extraction via `PyPDFLoader` within an asynchronous thread worker.
   - Fallback: Evaluates extractable character count. If character count is insufficient (< 30 characters), detects image-based scanned PDFs and executes OCR extraction page-by-page.
3. **Hierarchical Chunking**:
   - Chunks text using `RecursiveCharacterTextSplitter` with `chunk_size=1000` and `chunk_overlap=200`.
   - Injects rich metadata into every chunk: `document_id`, `user_id`, `page`, `chunk_index`, and `ocr` flag.
4. **Vector Indexing**:
   - Embeds chunks locally using HuggingFace Sentence Transformers (`all-MiniLM-L6-v2`, 384-dimensional dense vectors).
   - Stores vectors in persistent user-isolated ChromaDB collections (`user_{user_id}`).
5. **Hybrid Semantic Retrieval & Candidate Reranking**:
   - Dual-stage retrieval pipeline: Computes dense vector cosine relevance (converted from Euclidean distance) and token-set lexical keyword overlap (`_compute_lexical_overlap`).
   - Applies calibrated weighted scoring: `0.70 * dense_score + 0.30 * lexical_score`.
   - Candidate pool retrieval: Retrieves `fetch_k = min(max(k * multiplier, min_pool), max_pool)` candidates before deduplicating identical or heavily overlapping chunks.
   - Neural reranking: Full candidate pool is reranked using Cross-Encoder (`cross-encoder/ms-marco-MiniLM-L-6-v2`), with graceful fallback to calibrated hybrid scores if reranker is unavailable.
   - Note on Retrieval Architecture: ResearchIQ Version 1 implements calibrated dense-lexical weighted fusion and CrossEncoder reranking; it does not implement Okapi BM25 inverted index scoring or Reciprocal Rank Fusion (RRF).

---

## 3. Evidence-Based Citation Verification Engine

To prevent LLM hallucinations, the platform features a dedicated citation verification module (`app/ai/citation_verifier.py`):

Claim-level citation verification combines bi-encoder semantic cosine similarity, lexical token overlap, and numerical consistency heuristics to assess whether generated claims are supported by retrieved evidence. This component is distinct from Cross-Encoder reranking (`cross-encoder/ms-marco-MiniLM-L-6-v2`), which operates as a neural reranker during candidate retrieval.

1. **Claim Extraction**:
   - Deconstructs LLM answers into atomic assertional sentences, stripping markdown boilerplate, greetings, and queries.
2. **Semantic & Lexical Alignment**:
   - Generates embeddings for each claim and calculates cosine similarity across retrieved evidence passages.
   - Computes n-gram lexical overlap against source passages.
   - Applies numerical consistency heuristics to verify that quantities, percentages, and metrics mentioned in claims match source context.
3. **Classification**:
   - **Supported** ($\ge 0.50$ score): Claim is directly corroborated by the cited document chunk.
   - **Partially Supported** ($0.30 \le \text{score} < 0.50$): Claim has conceptual backing but differs in specifics.
   - **Unsupported** ($< 0.30$ score): Claim is ungrounded or absent in the source material.
4. **Scoring & Grounding Score Index**:
   $$\text{Grounding Score} = \frac{\text{Supported} + 0.5 \times \text{Partially Supported}}{\text{Supported} + \text{Partially Supported} + \text{Unsupported}} \times 100$$
   - **Supported** claims contribute full weight ($1.0$).
   - **Partially Supported** claims contribute half weight ($0.5$).
   - **Unsupported** claims contribute zero weight ($0.0$).
   - **Unverified** claims are excluded from the evaluated-claims denominator.
   - When no evaluated claims exist (e.g. zero claims extracted or all claims unverified), `grounding_score` evaluates strictly to `None` (null).
   - **Corroboration Index Nature**: The Grounding Score is an evidence corroboration index measuring explicit textual alignment with source context, NOT an empirical probability of truth, factual certainty, or statistical confidence metric.
   Returned alongside answers in chat, comparison, and research workflows.
5. **PDF Provenance & Visual Highlighting**:
   - PDF page navigation and text highlighting are implemented in the Autonomous Research workspace and the Multi-Document Comparison modal.
   - The frontend derives highlight positions from PDF.js text-layer information and anchor phrases (`source_page`, `anchor_phrase`, `char_offset`). It does not rely on backend-generated bounding-box coordinates.

### 3.1 Multi-Document Comparative Verification & Visual Provenance (Phase 5 Stage 2)

To ground cross-document comparative analysis without hallucinations, the system implements a dedicated multi-document verification subsystem:

1. **Deterministic Evidence Selection (Stage 2.1)**:
   - Dynamic per-document chunk budget allocation: $\lfloor 20 / N \rfloor$ chunks per document for $N \in [2, 5]$ documents.
   - Summarization integration: Combines hierarchical executive document summaries with dimensional hybrid retrieval triggered by explicit comparison dimensions.
   - Deduplication and neural reranker fallback: Guarantees deterministic, order-stable candidate selection across repeated runs.
   - Strict tenant isolation: Retains user-isolated ChromaDB collections and filters out any cross-tenant documents.

2. **Multi-Document Citation Verification Engine (Stage 2.2)**:
   - Claims are mapped across multiple documents simultaneously.
   - Grouping evidence by `document_id` ensures that claims comparing Document A and Document B can be corroborated across independent document boundaries.
   - Dense bi-encoder semantic cosine similarity + lexical n-gram token overlap scoring with graceful degradation to lexical matching if the embedding service is offline.
   - Multi-document quantitative consistency checking: Numerical metrics are validated against individual document chunks via numerical token overlap heuristics (`_extract_numbers`), penalizing zero-overlap chunks (`min(score * 0.30, 0.25)`).
   - Precision anchor phrase and character offset extraction (`_extract_anchor_phrase`, `char_offset`).

3. **Additive Structured Schema & Atomic Prompting (Stage 2.3)**:
   - 100% backward-compatible `ComparisonResponse` schema extending legacy 10 dimensions with `structured_similarities`, `structured_differences`, `structured_contradictions`, `claims`, and `verification` (`ComparisonVerificationSummary`).
   - `COMPARISON_PROMPT` enforces strict untrusted context delimiters (`<untrusted_document_context>`), prompt injection resistance, and atomic comparative assertions.

4. **Frontend Citations & Deep-Linked PDF Navigation (Stage 2.4)**:
   - Evidence Grounding Summary banner displaying the overall Grounding Score index ($\frac{\text{Supported} + 0.5 \times \text{Partial}}{\text{Total}} \times 100$) and claim breakdown.
   - Claim verification pills: `Supported` (emerald), `Partial` (amber), `Unsupported` (rose), and `Metrics Verified` badges.
   - Interactive source citation chips: Deep-links directly to the exact target PDF page in `PDFViewerModal` (`z-[60]`) with canvas rendering and passage highlighting.
   - Smooth return to comparison modal on close without data loss or re-fetching.

---

## 4. LangGraph Autonomous Research State Machine

```
                      +-------------------+
                      |   analyze_query   |
                      +---------+---------+
                                |
             +------------------+------------------+
             | (documents)      | (both)           | (web)
             v                  v                  v
    +--------------------+      |         +------------------+
    | retrieve_documents |      |         |   web_research   |
    +---------+----------+      |         +--------+---------+
              |                 |                  |
              +--------+--------+                  |
                       |                           |
                       v                           |
              +------------------+                 |
              |   web_research   |                 |
              +--------+---------+                 |
                       |                           |
                       v                           v
              +--------+---------------------------+---------+
              |                collect_evidence              |
              +------------------------+---------------------+
                                       |
                                       v
              +------------------------+---------------------+
              |                generate_answer               |
              +------------------------+---------------------+
                                       |
                                       v
              +------------------------+---------------------+
              |                verify_citations              |
              +------------------------+---------------------+
                                       |
                                       v
              +------------------------+---------------------+
              |                finalize_answer               |
              +------------------------+---------------------+
                                       |
                                       v
                                    [ END ]
```

---

## 5. Security & Isolation Architecture

- **Stateless JWT Authentication**: Tokens signed with HS256 secret.
- **Strict Data Isolation**: Vector collections and database queries enforce `user_id` filtering on all operations.
- **Provider Decoupling**: External LLM 401/429/502 errors map to HTTP 502 Bad Gateway at the application layer, ensuring external service downtime never clears local user auth tokens.
- **Bcrypt 72-Byte Truncation Protection**: Bcrypt algorithms inherently truncate passwords beyond 72 bytes. ResearchIQ enforces strict UTF-8 byte validation (`len(password.encode('utf-8')) <= 72`) at registration and change-password endpoints. Login verifies credentials with safe 72-byte truncation prior to `bcrypt.checkpw()`.
- **API Surface & Client Mapping**: The backend exposes exactly 30 OpenAPI path-method operations across authentication, document management, chat, and research. The frontend service layer mirrors these operations across 4 modular clients (`authService`, `documentService`, `chatService`, `researchService`).
- **OCR Subsystem Execution Requirements**:
  - Native Windows: Requires local host installation of Tesseract OCR (`tesseract.exe` on PATH) and Poppler utilities (`pdftoppm.exe` on PATH for `pdf2image`). When missing, the application logs a warning and marks image-only documents unextracted without service disruption.
  - Docker Container: `backend/Dockerfile` installs `tesseract-ocr` and `poppler-utils` via `apt-get`. Runtime OCR execution inside containers requires an operational Docker Engine daemon.
- **In-Process Document Ingestion Concurrency**: PDF parsing, text extraction, and vector embedding execute asynchronously within Python worker threads (`asyncio.to_thread`). Ingestion concurrency is constrained by the host process CPU and memory; distributed background task queues (e.g. Celery/Redis) are Version 2 architectural considerations.

---

## 6. File Storage & Absolute Path Resolution Architecture

To eliminate working-directory sensitivity across Windows development, Linux environments, and Docker containers, ResearchIQ implements an absolute, anchored storage hierarchy:

1. **Canonical Local Storage Root**:
   - The backend root directory (`BACKEND_DIR = Path(__file__).resolve().parent.parent.parent`) acts as the deterministic anchor.
   - Default locations:
     - SQLite Database: `backend/data/researchiq.db`
     - PDF Document Uploads: `backend/uploads/`
     - Vector Database: `backend/chroma_db/`
2. **Environment Variable Normalization**:
   - Relative paths defined in `DATA_DIRECTORY`, `UPLOAD_DIRECTORY`, `CHROMA_PERSIST_DIRECTORY`, and `DATABASE_URL` are automatically normalized relative to `BACKEND_DIR`.
   - Explicit absolute paths (e.g., Docker `/app/data` or Windows `C:\data`) are strictly preserved.
3. **Database URL Extraction**:
   - SQLite connection strings are parsed via SQLAlchemy `make_url()`.
   - Handles Windows drive letters (e.g., `sqlite+aiosqlite:///C:/path/db.sqlite3`), POSIX absolute paths (`sqlite+aiosqlite:////app/data/db.sqlite3`), and in-memory databases (`sqlite+aiosqlite:///:memory:`).
4. **Verified Document Resolution & Backward Compatibility**:
   - Document operations (`stream_document_file`, `delete_document`, `delete_account`) use `get_verified_document_path()`.
   - Strips directory traversal components via `os.path.basename`.
   - Validates directory containment via `Path.relative_to()` to prevent symlink and traversal exploits.
   - Checks the canonical `backend/uploads/` directory first, falling back to legacy root `uploads/` for backward compatibility.
5. **Cross-Platform Docker Hugging Face Cache**:
   - `docker-compose.yml` mounts the host Hugging Face model cache using `${HF_CACHE_DIR:-${USERPROFILE:-${HOME:?Error...}}}/.cache/huggingface`, ensuring reliable operation across Windows, macOS, and Linux hosts.

---

## 7. User Settings Persistence & End-to-End LLM Preference Integration

ResearchIQ enforces persistent user-specific model hyperparameters and propagation across all AI generation workflows:

1. **Dedicated Database Schema (`UserSettings`)**:
   - Stored in SQLite with cascading foreign key deletion linked to `User`.
   - Fields: `default_model` (whitelisted model ID, default: `openai/gpt-4o-mini`), `default_temperature` (float `0.0 <= temp <= 1.0`, default: `0.2`), `created_at`, and `updated_at`.
   - Atomic creation in the same transaction upon user registration.
   - Savepoint-isolated (`session.begin_nested()`) get-or-create fallback for existing legacy user accounts.
2. **REST Endpoints & Validation**:
   - `GET /api/auth/settings`: Retrieves authenticated user's persistent configuration.
   - `PUT /api/auth/settings`: Updates model or temperature with strict Pydantic validation against whitelist (`openai/gpt-4o-mini`, `anthropic/claude-3.5-haiku`, `meta-llama/llama-3.3-70b-instruct`) and temperature bounds.
3. **Decoupled LLM Factory (`get_llm`)**:
   - Supports explicit `model` and `temperature` parameters while preserving legacy default temperature `0.3` when `temperature=None`.
   - Detailed model-aware error formatting in `handle_llm_exception` (naming requested model on HTTP 404).
4. **End-to-End Preference Propagation Across 5 Workflows**:
   - **Synchronous Chat (`POST /api/chat/`)**: Resolves preferences prior to calling `rag_chain.ask_question`, recording active model in usage telemetry.
   - **Streaming Chat (`POST /api/chat/stream`)**: Loads user preferences upfront before returning `StreamingResponse`, passing `user_model` and `user_temperature` to the token stream generator.
   - **Document Summarization (`POST /api/documents/{id}/summarize`)**: Resolves preferences and passes `model` and `temperature` into the map-reduce pipeline.
   - **Document Comparison (`POST /api/documents/compare`)**: Resolves preferences and passes `model` and `temperature` into `rag_chain.compare_documents`.
   - **LangGraph Research (`POST /api/research/`)**: Propagates user settings through `graph.run_research` into `ResearchState`; query classification (`analyze_query`) is pinned to `temperature=0.0` for deterministic routing, while synthesis (`generate_answer`) dynamically utilizes the user's preferred model and temperature.
5. **Frontend Client Integration (`Settings.jsx`)**:
   - Loads persisted preferences on mount via `authService.getSettings()`.
   - Real-time temperature slider and model dropdown with dedicated "Save Model Settings" action.
   - Loading spinners, disabled states during I/O, and accessible toast feedback.

---

## 8. Multi-Document Comparison Architecture (Phase 5 Stage 1)

Phase 5 Stage 1 introduces an aligned, hardened multi-document comparative synthesis workflow across the backend and frontend:

1. **Three-Tier Validation Pipeline (`routes/documents.py`)**:
   - **Tier 1 (Syntax & Ownership)**: Enforces UUID/string validation and verifies that all requested documents belong to the authenticated `user_id` (`HTTP 400`, `404`, or `403`).
   - **Tier 2 (Ingestion Lifecycle Readiness)**: Checks document status in SQLite; rejects any document that is not `"ready"` (e.g. `processing`, `chunking`, `failed`, `pending`) with a descriptive `HTTP 422 Unprocessable Entity`.
   - **Tier 3 (Vectorstore Content Verification)**: Queries the user's isolated ChromaDB collection to verify indexed chunks exist for each requested document; rejects empty/unindexed documents with `HTTP 422`.
2. **Selection Bounds & Duplicate Rejection**:
   - `CompareRequest` enforces a strict minimum of 2 and maximum of 5 documents (`min_length=2, max_length=5`).
   - Rejects duplicate document IDs in the request body with `HTTP 400 Bad Request`.
3. **Untrusted Prompt Context Isolation**:
   - Extracted text excerpts from compared documents are wrapped inside explicitly demarcated `<untrusted_document_context>` XML-style blocks within `prompts.py` (`COMPARISON_PROMPT`).
   - Strict anti-injection instructions instruct the LLM to treat document contents purely as passive data and ignore embedded instructions.
4. **Structured Schema Alignment & Error Normalization**:
   - Output adheres to a 10-dimensional analytical schema (`overview`, `research_problem`, `methodology_comparison`, `approach`, `datasets`, `results_comparison`, `similarities`, `differences`, `contradictions_or_conflicts`, `key_takeaways`, `documents`).
   - Traps JSON decode errors and non-dict LLM outputs with structured `LLMError` (`HTTP 502 Bad Gateway`).
   - Normalizers (`_clean_str`, `_clean_list`) provide safe defaults preventing UI rendering failures.
5. **Frontend Event-Isolated Selection Workflow**:
   - `DocumentCard.jsx` attaches `onClick={(e) => e.stopPropagation()}` to the selection checkbox, isolating document selection from the parent card's `onClick` navigation handler (`DEF-16`).
   - `Documents.jsx` renders compared document chips, floating comparison trigger bar with selection counts, 5-document capping feedback, and structured fallback messages for empty analytical sections.

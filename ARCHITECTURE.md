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
|  - Async SQLAlchemy + aiosqlite        |   |  - Local Persistent Storage (./chroma_db)   |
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
5. **Hybrid Semantic Retrieval**:
   - Dual-stage retrieval: Computes vector cosine similarity and keyword token overlap.
   - Applies weighted scoring (`0.70 * dense + 0.30 * lexical`).
   - Deduplicates identical or heavily overlapping chunks before feeding top-k results to prompts.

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
4. **Scoring**:
   $$\text{Verification Score} = \frac{\text{Supported} + 0.5 \times \text{Partially Supported}}{\text{Total Claims}} \times 100$$
   Returned alongside answers in chat and research workflows.
5. **PDF Provenance & Visual Highlighting**:
   - PDF page navigation and text highlighting are implemented in the Autonomous Research workspace.
   - The frontend derives highlight positions from PDF.js text-layer information and anchor phrases (`source_page`, `anchor_phrase`, `char_offset`). It does not rely on backend-generated bounding-box coordinates.
   - Interactive Chat currently displays static citation badges and does not open the PDF viewer.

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


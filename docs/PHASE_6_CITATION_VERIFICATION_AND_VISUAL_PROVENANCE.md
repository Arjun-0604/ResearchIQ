# ResearchIQ — Phase 6: Advanced Citation Verification, PDF Viewer & Visual Evidence Provenance

## 1. Executive Summary

Phase 6 introduces a production-grade, interactive evidence provenance and document inspection system to **ResearchIQ**. Users can now seamlessly connect high-level research answers to original source documents down to the exact page, chunk, and visual passage.

Key achievements:
- **Claim-Level Grounding**: Decomposes synthesized research answers into discrete factual claims and evaluates their empirical support against retrieved document excerpts.
- **Empirical Scoring & Numerical Grounding**: Employs dense vector embeddings, lexical keyword overlap, and quantitative figure auditing to classify claims as `supported`, `partially_supported`, or `unsupported`.
- **Embedded PDF Canvas Viewer**: Renders uploaded PDF documents directly in the web application using `pdfjs-dist` with page navigation, zoom controls, and offline-bundled web workers.
- **Visual Passage Highlighting**: When a user clicks a citation, ResearchIQ automatically reveals the viewer, jumps to the cited page, converts text transform coordinates, and visually highlights the matching passage with a pulsing overlay.
- **Graceful Fallback**: If visual matching on canvas fails (e.g. OCR differences or complex formatting), ResearchIQ navigates to the cited page and displays the exact cited excerpt in a dedicated evidence drawer without falsely claiming an exact highlight.
- **Security & Authorization**: Re-uses Phase 4 authenticated byte-range streaming (`/api/documents/{id}/file`) enforcing strict user ownership checks and path traversal protections.

---

## 2. Architecture & Provenance Flow

```mermaid
flowchart TD
    A[Synthesized Answer] --> B[Citation Verifier: _split_into_claims]
    B --> C[Claim Embeddings + Lexical Overlap + Number Auditing]
    C --> D[Claim-to-Evidence Association: Document ID, Page, Chunk ID, Anchor Phrase]
    D --> E[Research Response Payload]
    E --> F[React Research Workspace: Claims & Sources Cards]
    F -->|User Clicks Citation / Source| G[PDFViewerModal Opened]
    G --> H[Authenticated Fetch: /api/documents/id/file]
    H --> I[PDF.js Canvas Page Render]
    I --> J{Text Layer Match?}
    J -- Yes --> K[Visual Highlighting Overlay on Canvas + Auto Scroll]
    J -- No --> L[Render Page + Display Excerpt in Evidence Inspector Drawer]
```

---

## 3. Claim-to-Evidence Data Structure

Each claim in `answer.claims` retains complete provenance metadata:

```json
{
  "claim": "Self-attention computational complexity scales quadratically O(N^2 * D) with sequence length.",
  "status": "supported",
  "confidence": 0.95,
  "source_document": "Transformer_Attention_Mechanisms.pdf",
  "source_page": 3,
  "source_excerpt": "Self-attention computational complexity is O(N^2 * D)...",
  "document_id": "66d01234567890abcdef1234",
  "chunk_id": 2,
  "passage_text": "Self-attention computational complexity is O(N^2 * D) where N is sequence length and D is representation dimension.",
  "anchor_phrase": "Self-attention computational complexity is O(N^2 * D)"
}
```

### Classification Criteria:
- **`supported`** ($\ge 50\%$ hybrid confidence): Strong dense vector similarity and high token/numerical alignment.
- **`partially_supported`** ($30\% - 50\%$ confidence): Moderate conceptual relevance with minor semantic gaps or partial numerical overlap.
- **`unsupported`** ($< 30\%$ confidence): Assertions lacking evidence in the indexed documents or exhibiting numerical hallucination.

---

## 4. Embedded PDF Viewer Implementation

Implemented in `frontend/src/components/PDFViewerModal.jsx`:

1. **Direct Canvas Rendering**:
   - Uses `pdfjs-dist` to render pages onto an HTML5 `<canvas>` element at user-selected scale ($75\%$ to $250\%$).
   - Completely offline-compatible via Vite-bundled worker (`pdf.worker.min.mjs`).
2. **Authenticated Streaming Integration**:
   - Fetches document binary data via Axios `documentService.getFileArrayBuffer(documentId)` with `Authorization: Bearer <token>`.
   - Never exposes private disk paths or raw filesystem URIs.
3. **Controls & Navigation**:
   - Page jumper and Previous/Next buttons with keyboard shortcuts (`ArrowLeft` / `ArrowRight`).
   - Zoom In (`+25%`), Zoom Out (`-25%`), and Reset Zoom ($125\%$).
   - Escape key dismisses modal.

---

## 5. Visual Passage Highlighting & Anchor Matching

1. **Anchor Phrase Extraction**:
   - In `backend/app/ai/citation_verifier.py`, `_extract_anchor_phrase(passage, claim)` extracts a distinctive 5–10 word phrase from the cited passage.
2. **Canvas Coordinate Projection**:
   - The viewer queries `page.getTextContent()`.
   - Matches tokens against `anchorPhrase` or `passageText`.
   - Projects PDF item transform matrices through `viewport.convertToViewportPoint(tx, ty)` into canvas pixel coordinates.
   - Renders translucent yellow bounding boxes (`bg-yellow-300/40 border border-yellow-500/70`) directly over the matching text.
3. **Resilient Fallback**:
   - If exact text layer coordinates cannot be extracted, the viewer sets `highlightFound = false`, keeps the canvas on the cited page, and highlights the cited text excerpt in the Evidence Inspector sidebar.

---

## 6. Security & Data Protection Controls

- **Strict Document Ownership**: Endpoint `GET /api/documents/{document_id}/file` enforces `doc.user_id == current_user.id` and raises HTTP 403 Forbidden for unauthorized requests.
- **Format Validation**: Document IDs and user IDs are validated against 24-character/32-character hexadecimal format via `validate_id()`, raising HTTP 400 Bad Request on invalid inputs.
- **Byte-Range Streaming (RFC 7233)**: Supports HTTP 206 Partial Content, `Accept-Ranges: bytes`, and HTTP 416 Range Not Satisfiable.
- **Token Security**: Tokens are passed via request headers (`Authorization: Bearer`), keeping query parameters free of credentials.

---

## 7. Quality Assurance & Test Verification

### 7.1 Backend Unit & Regression Suite
- **Phase 6 Citation Provenance Suite** (`backend/tests/test_phase6_citation_provenance.py`):
  - **12/12 passed (100%)** in 29.01s.
- **Full Backend Regression Suite** (`pytest backend/tests -q`):
  - **110/110 passed (100%)** in 68.02s. Zero regressions across all phases.

### 7.2 Frontend Production Build
- `npm run build`: **1760 modules transformed, 0 errors in 15.20s**.

### 7.3 Playwright End-to-End Suite
- `npx playwright test`: **12/12 passed (100%)** in 23.9s:
  - 10 full user journeys (Landing, Signup, Login, Upload, Summarize, Chat, Settings).
  - 2 Phase 6 tests (Claim-level veracity breakdown, interactive citation button, modal rendering, passage provenance, Escape key dismissal).

---

## 8. Known Limitations & Future Roadmap

- **Multi-Page Passages**: Passages spanning page boundaries are currently anchored to the primary cited page; subsequent pages can be viewed via manual page navigation.
- **Scanned Text (Pure Bitmaps)**: If a PDF lacks an embedded text layer (scanned image without OCR), text coordinates cannot be projected onto canvas; the viewer gracefully displays the cited excerpt in the sidebar evidence drawer.


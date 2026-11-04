# ResearchIQ — Phase 3: Frontend Baseline Audit Report

**Date:** 2026-11-05
**Auditor:** Senior Full-Stack Engineer, React Developer & QA Architect
**Git Branch:** `phase-3/frontend-e2e`
**Base Commit:** `988170b` (`test(phase-2): add integration coverage and stabilize backend configuration`)
**Target Repository:** `https://github.com/Arjun-0604/ResearchIQ.git`

---

## 1. Executive Summary

Phase 3 focuses on frontend development, UI/UX polish, API integration consistency, and end-to-end browser verification for **ResearchIQ — AI Research Document Agent**.

This baseline audit evaluates the existing React single-page application (SPA), inspects all components, contexts, layouts, and API service layers against FastAPI backend routes, identifies UX defects and integration gaps, reviews testing infrastructure, and provides a structured implementation plan.

---

## 2. Git State & Branch Safety

- **Current Branch:** `phase-3/frontend-e2e`
- **Base Branch:** `phase-2/integration-testing` (Commit: `988170b`)
- **Remote Origin:** `https://github.com/Arjun-0604/ResearchIQ.git`
- **Main Branch:** Intact at commit `c27e701`
- **Working Tree:** Clean, zero uncommitted modifications

---

## 3. Frontend Architecture Overview

- **Build Tool:** Vite v5.4.0 (ESM)
- **Framework:** React v18.3.0
- **Router:** React Router DOM v6.26.0 (Client-side routing with `BrowserRouter`, nested protected routes)
- **Styling:** Tailwind CSS v3.4.0 with `@tailwindcss/typography`, PostCSS, and Autoprefixer
- **State Management:** React Context API
  - `AuthContext`: Manages user state, JWT tokens (`localStorage`), and session validation via `/api/auth/me`.
  - `ToastContext`: Notification dispatcher (success, error, info).
- **HTTP & Streaming:**
  - `axios` (v1.7.0): Handles REST API interactions with JWT interceptor.
  - Native `fetch` with `ReadableStream` (`getReader()`, `TextDecoder`): Handles Server-Sent Events (SSE) streaming for real-time chat tokens and LangGraph research progress.
- **Icons & Markdown:** `lucide-react` (v0.400.0) and `react-markdown` (v9.0.0).
- **Speech API:** Web Speech API (`SpeechRecognition` / `webkitSpeechRecognition`) for voice input in chat.

---

## 4. Feature Verification & Audit

### 4.1 Working Features Confirmed
1. **Landing Page (`Landing.jsx`):** Responsive hero, feature showcase, architecture overview, and direct auth navigation.
2. **Authentication Flow (`Login.jsx`, `Signup.jsx`, `AuthContext.jsx`):**
   - User registration with client-side validation (8-character minimum, password confirmation).
   - Auto-login on successful registration.
   - JWT storage in `localStorage` and request interceptor injection (`Authorization: Bearer <token>`).
   - Route protection via `ProtectedRoute.jsx` with redirection to `/login`.
3. **Dashboard (`Dashboard.jsx`):**
   - Aggregates workspace metrics (`GET /api/documents/stats`).
   - Displays recent documents and research tasks with deep-link navigation.
4. **Document Management (`Documents.jsx`, `UploadBox.jsx`):**
   - Drag-and-drop file upload with `.pdf` validation and 20 MB size limit.
   - Background document status polling (`uploading` -> `processing` -> `chunking` -> `embedding` -> `ready`).
   - Document search filtering by filename.
   - Multi-document selection for comparative analysis (`POST /api/documents/compare`).
   - Hierarchical summarization on document detail view (`POST /api/documents/{id}/summarize`).
5. **RAG Chat & Real-Time Streaming (`Chat.jsx`, `ChatMessage.jsx`):**
   - Multi-conversation persistence and switching (`GET /api/chat/conversations`).
   - Conversation renaming and deletion.
   - Document scope filtering for focused Q&A.
   - Server-Sent Events (SSE) streaming (`POST /api/chat/stream`) with real-time token rendering.
   - Citation veracity audit badge rendering confidence scores and claim-level breakdown.
6. **Agentic Research Workspace (`Research.jsx`):**
   - Multi-step LangGraph workflow orchestration (`POST /api/research/`).
   - Real-time step progress streaming via SSE (`GET /api/research/{id}/events`).
   - Dossier display with executive summary, methodology, and citations.
   - Direct report export to PDF, DOCX, and Markdown formats.
7. **User Settings (`Settings.jsx`):**
   - Profile name update (`PUT /api/auth/profile`).
   - Password change (`PUT /api/auth/change-password`).
   - Permanent account deletion with confirmation prompt (`DELETE /api/auth/account`).

---

## 5. Identified Gaps, Bugs & Technical Debt

### 5.1 Architecture & API Integration Gaps
1. **Missing Admin Functionality:**
   - The user specification mentions verifying admin panel, user management, and role-based UI visibility.
   - **Finding:** Neither the frontend (`App.jsx`, `Sidebar.jsx`) nor the backend (`backend/app/main.py`) defines an admin panel, admin routes, or user role attributes (`role` / `is_admin`). Ordinary user isolation is enforced, but administrative management is not implemented.
2. **FastAPI Trailing Slash Inconsistencies:**
   - In `frontend/src/services/documents.js`, `documentService.list()` calls `/api/documents` (without slash), while the backend route is registered as `prefix="/api/documents"`, `@router.get("/")` (canonical: `/api/documents/`). Starlette issues a 307 redirect. Normalizing client paths eliminates round-trip latency.
3. **Session Expiry Handling in Axios Interceptor:**
   - In `frontend/src/services/api.js`, the response interceptor only wipes tokens on 401 if specific URL substrings match (`/api/auth/me`, `/api/auth/refresh`). If an authenticated endpoint (e.g. `/api/documents/`) returns 401 because a token expired during use, the user is not automatically redirected to `/login`.
4. **Document Polling Memory Leak:**
   - In `Documents.jsx`, `handleUpload` initiates a `setInterval` timer to poll document status. If the user navigates away before processing finishes, the interval is not cancelled, causing unmounted state updates.

### 5.2 UI/UX Polish Issues
1. **Fragmented Branding:**
   - App headers display "AI Research Document Agent" while backend and project identity is **ResearchIQ**. UI headers, sidebar, landing page, and browser tab titles should be consistently unified to **ResearchIQ**.
2. **Browser Confirm Dialogs for Destructive Actions:**
   - Document deletion in `Documents.jsx` and `DocumentDetail.jsx` uses `window.confirm()`. Native browser popups freeze thread execution and break UI aesthetics. A customized, accessible React confirmation modal provides a significantly more professional UX.
3. **Mobile Chat Layout Viewport Collision:**
   - In `Chat.jsx`, the conversation list and message history are arranged in a horizontal flex layout on desktop (`md:flex-row`). On smaller mobile viewports (`< 768px`), the conversation list remains stacked on top of the chat area, pushing the input box out of view. A mobile thread drawer/toggle is needed.
4. **Keyboard Accessibility:**
   - Interactive list items (conversations in `Chat.jsx`, recent research items in `Dashboard.jsx`) lack `role="button"`, `tabIndex={0}`, and Enter/Space keyboard handlers.

### 5.3 Testing Infrastructure Gap
- **No Existing Frontend Tests:** `frontend/package.json` contains no test dependencies (no Vitest, Jest, or Playwright).
- **Goal for Phase 3:** Implement an automated browser-based E2E test suite (using Playwright or Puppeteer) or automated component/integration testing scripts to validate the end-to-end user journey.

---

## 6. Proposed Phase 3 Implementation Plan

| Task # | Task Description | Scope & Impact | Complexity | Priority |
| :--- | :--- | :--- | :--- | :--- |
| **P3-01** | **API Service Normalization & Token Interceptor Fix** | Normalize endpoint trailing slashes in `documents.js`, `chat.js`, `research.js`; ensure all 401 responses gracefully redirect to `/login`. | Low | High |
| **P3-02** | **Unified ResearchIQ Branding & Title Consistency** | Update brand assets, `Sidebar.jsx`, `Landing.jsx`, `DashboardLayout.jsx`, and `index.html` to consistently display **ResearchIQ**. | Low | High |
| **P3-03** | **Polished Modal Dialogs & Unmount Cleanup** | Replace `window.confirm` with a reusable React Modal component; store upload polling intervals in `useRef` with cleanup on unmount. | Medium | High |
| **P3-04** | **Responsive Mobile Layout for Chat** | Implement collapsible mobile sidebar drawer for thread selection in `Chat.jsx` to optimize mobile and tablet viewports. | Medium | Medium |
| **P3-05** | **Accessibility & Keyboard Navigation** | Add ARIA labels, focus visible indicators, and keyboard event handlers across document cards, chat items, and action buttons. | Low | Medium |
| **P3-06** | **End-to-End Browser Testing Suite Setup** | Add Playwright E2E test harness covering login, document upload, RAG chat query, citation rendering, and report export. | High | High |
| **P3-07** | **Regression Testing & Phase 3 Deliverables** | Run backend pytest suite, frontend production build, and E2E browser tests; produce all five Phase 3 markdown reports. | Medium | High |

---

## 7. Files Likely to Require Modification

1. `frontend/src/services/api.js`
2. `frontend/src/services/documents.js`
3. `frontend/src/services/chat.js`
4. `frontend/src/services/research.js`
5. `frontend/src/components/Sidebar.jsx`
6. `frontend/src/components/ConfirmModal.jsx` (New)
7. `frontend/src/pages/Landing.jsx`
8. `frontend/src/pages/Documents.jsx`
9. `frontend/src/pages/DocumentDetail.jsx`
10. `frontend/src/pages/Chat.jsx`
11. `frontend/src/pages/Research.jsx`
12. `frontend/index.html`
13. `frontend/package.json` (Playwright / testing dependencies)
14. `docs/PHASE_3_*` documentation suite

---

## 8. Risks and Dependencies

1. **Browser Automation in Windows Environment:**
   - Running Playwright browser binaries on Windows may require downloading Chromium binaries (`npx playwright install`). If network or sandboxing restricts browser downloads, standalone integration contract tests with live server probing will serve as fallback.
2. **Backend API Stability:**
   - Frontend changes must strictly adhere to existing FastAPI schemas (`RegisterRequest`, `LoginRequest`, `ChatRequest`, `ResearchRequest`) to ensure zero backend regression.
3. **No Admin Backend Route:**
   - Admin functionality requested in the prompt will be clearly noted as an architectural boundary (backend does not provide role-based endpoints; all user actions are multi-tenant isolated).

---

## 9. Baseline Audit Recommendation

### **READY FOR PHASE 3 IMPLEMENTATION**

The frontend codebase is well-structured, modern, and substantially complete. The identified issues are focused, addressable without rewriting architectural foundations, and will elevate ResearchIQ into a polished, portfolio-grade AI engineering application.

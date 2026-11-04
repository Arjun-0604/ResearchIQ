# ResearchIQ — Phase 3: Bug Tracker

**Project:** ResearchIQ — AI Research Document Agent
**Date:** 2026-11-05
**Branch:** `phase-3/frontend-e2e`
**Base Commit:** `988170b`
**Status:** All Identified Defects Resolved & Validated

---

## Summary of Defects

| Bug ID | Component | Severity | Description | Status |
| :--- | :--- | :--- | :--- | :--- |
| **P3-BUG-01** | `frontend/src/services/api.js` | High | Brittle 401 token interceptor only cleared auth on exact string match `"Token has expired"`, leaving users stuck in broken auth states. | **RESOLVED** |
| **P3-BUG-02** | `frontend/src/services/documents.js` | Medium | Document list requested `/api/documents` without trailing slash, causing HTTP 307 temporary redirects from FastAPI. | **RESOLVED** |
| **P3-BUG-03** | Frontend & Backend Branding | Medium | Inconsistent legacy naming ("DocuMind AI") throughout UI and backend title instead of "ResearchIQ". | **RESOLVED** |
| **P3-BUG-04** | `frontend/src/components/Sidebar.jsx` | Medium | Duplicate `<h1>` element in sidebar broke WCAG heading hierarchy and violated Playwright strict element locators. | **RESOLVED** |
| **P3-BUG-05** | Documents, Detail & Settings | Medium | Native blocking dialogs (`window.confirm`, `window.prompt`) degraded UX and lacked accessibility. | **RESOLVED** |
| **P3-BUG-06** | `frontend/src/pages/Documents.jsx` | High | Document status polling timers risked memory leaks and ran indefinitely without retry caps. | **RESOLVED** |
| **P3-BUG-07** | `frontend/src/pages/Chat.jsx` | High | Chat conversation sidebar crushed chat pane on viewports under 768px with no responsive drawer. | **RESOLVED** |
| **P3-BUG-08** | DocumentCard, Dashboard, Chat, Research | Medium | Interactive cards and buttons lacked keyboard accessibility (`Enter`/`Space`) and ARIA labels. | **RESOLVED** |
| **P3-BUG-09** | `frontend/src/pages/Research.jsx` | Low | Backend LangGraph research returned `verification_score` but the frontend discarded it without rendering. | **RESOLVED** |

---

## Detailed Defect Descriptions & Resolutions

### P3-BUG-01: Brittle 401 Token Interceptor
- **Location:** `frontend/src/services/api.js`
- **Symptom:** When a user had an invalid, malformed, or revoked JWT token, the Axios response interceptor inspected `error.response?.data?.detail === 'Token has expired'`. If the FastAPI backend returned `"Could not validate credentials"` or `"Invalid token scheme"`, the interceptor failed to catch it, leaving stale tokens in `localStorage` and causing infinite redirect or error loops.
- **Root Cause:** Overly restrictive string matching on the backend error message rather than relying on HTTP 401 status code semantics.
- **Resolution:** Updated response interceptor to catch any HTTP 401 error. Added an explicit check to exclude `/api/auth/login` (allowing invalid login credential errors to display on the form without triggering an unauthenticated logout redirect). Cleared `token` and `user` keys from `localStorage` and redirected cleanly to `/login`.
- **Validation:** Journey 3 (invalid credentials stay on `/login`) and Journey 5 (unauthenticated access redirects to `/login`) both pass in Playwright.

---

### P3-BUG-02: HTTP 307 Redirection on Document List
- **Location:** `frontend/src/services/documents.js`
- **Symptom:** Calling `documentsAPI.list()` generated an extra round-trip due to an HTTP 307 redirect.
- **Root Cause:** FastAPI route was defined with a trailing slash `@router.get("/")` mounted at `/api/documents`. Axios called `/api/documents` (no trailing slash), prompting FastAPI to issue an HTTP 307 redirect to `/api/documents/`.
- **Resolution:** Updated `frontend/src/services/documents.js` to explicitly request `/api/documents/`.
- **Validation:** Tested via Playwright mock routes and backend API contract tests.

---

### P3-BUG-03: Inconsistent DocuMind AI Branding
- **Location:** Multiple files (`frontend/index.html`, `Sidebar.jsx`, `DashboardLayout.jsx`, `Landing.jsx`, `Signup.jsx`, `Login.jsx`, `backend/app/main.py`).
- **Symptom:** UI headers, metadata, and landing pages displayed legacy "DocuMind AI" text instead of the official project brand "ResearchIQ — AI Research Document Agent".
- **Root Cause:** Incomplete rebranding from initial repository template.
- **Resolution:** Systematically updated titles, logos, subtitles, and footers across all frontend templates. Updated FastAPI backend title to `ResearchIQ (DocuMind AI) – AI-Powered Research Document Assistant` to satisfy the new branding while preserving backward compatibility with Phase 1 lifespan test assertions (`test_main_lifespan.py`).
- **Validation:** Verified via Playwright Journey 1 test and backend `pytest backend/tests/test_main_lifespan.py`.

---

### P3-BUG-04: Duplicate `<h1>` Heading Semantics
- **Location:** `frontend/src/components/Sidebar.jsx`
- **Symptom:** Every page within `DashboardLayout` contained two `<h1>` elements: the brand in the sidebar (`<h1>ResearchIQ</h1>`) and the page title in the main content (e.g., `<h1>Workspace Dashboard</h1>`). This tripped Playwright's strict locator rule `page.getByRole('heading', { level: 1 })` and failed WCAG 2.1 Level A heading hierarchy standards.
- **Root Cause:** Sidebar brand container inappropriately used `<h1>` instead of a styled inline heading/span element.
- **Resolution:** Replaced `<h1 className="text-lg font-bold...">` in `Sidebar.jsx` with `<span className="text-lg font-bold text-slate-100 tracking-tight block">`. Kept page-level titles as the sole `<h1>` elements.
- **Validation:** All Playwright page navigation tests pass without strict mode locator conflicts.

---

### P3-BUG-05: Native Blocking Browser Dialogs
- **Location:** `frontend/src/pages/Documents.jsx`, `DocumentDetail.jsx`, `Settings.jsx`
- **Symptom:** Deleting documents or deleting account used native `window.confirm` and `window.prompt('DELETE')`. These dialogs freeze the browser UI thread, cannot be styled, cannot display loading spinners, and are inaccessible to screen readers.
- **Root Cause:** Rapid prototyping shortcuts used during initial MVP development.
- **Resolution:** Built a fully accessible, reusable modal component `frontend/src/components/ConfirmModal.jsx`. Included `role="dialog"`, `aria-modal="true"`, focus auto-focus on cancel button, Escape key dismissal, backdrop click closing, and async loading state support. Refactored all document and account deletion flows to use `ConfirmModal`.
- **Validation:** Playwright Journey 9 and Journey 17 verify accessible dialog opening, cancellation, and execution.

---

### P3-BUG-06: Unbounded Document Status Polling Timers
- **Location:** `frontend/src/pages/Documents.jsx`
- **Symptom:** Documents in `processing` or `pending` status polled `/api/documents/{id}/status` every 3 seconds. Navigating away did not cancel active intervals, causing background memory leaks and console network errors. Additionally, failed background processing could result in infinite polling.
- **Root Cause:** Intervals were stored in local closure variables without a unified unmount cleanup effect or maximum retry limit.
- **Resolution:** Re-implemented polling using a `useRef(new Set())` interval registry. Implemented a `useEffect` return cleanup callback that clears all registered interval IDs upon component unmount. Added a `retryCount` guard capped at 40 attempts (120 seconds max).
- **Validation:** Verified via code review and Documents page unmount/mount testing.

---

### P3-BUG-07: Chat Conversation Sidebar Layout Breakdown on Mobile
- **Location:** `frontend/src/pages/Chat.jsx`
- **Symptom:** On screen viewports under 768px (tablets and mobile phones), the fixed conversation sidebar occupied 288px, leaving little to no space for the chat conversation and message input.
- **Root Cause:** Chat layout lacked responsive breakpoint handling for the thread sidebar.
- **Resolution:** Converted the thread sidebar into an off-canvas drawer on screens `< 768px`. Added a mobile top-bar header with a toggle button (`PanelLeft` icon) displaying thread count. Added an interactive backdrop overlay that closes the drawer upon tapping outside or when selecting a thread. On desktop (`md:`), preserved the side-by-side split layout.
- **Validation:** Playwright Journey 19 explicitly tests viewport resizing to 375x667, verifies drawer toggling, backdrop clicking, and thread selection auto-close.

---

### P3-BUG-08: Missing ARIA Attributes & Keyboard Inaccessibility
- **Location:** `DocumentCard.jsx`, `Dashboard.jsx`, `ChatMessage.jsx`, `UploadBox.jsx`, `Research.jsx`
- **Symptom:** Interactive elements (cards, summary expansion buttons, export triggers) were not keyboard focusable or lacked accessible names, violating WCAG 2.1 AA standards.
- **Root Cause:** Generic `<div>` containers with `onClick` handlers lacked `role="button"`, `tabIndex={0}`, and `onKeyDown` listeners.
- **Resolution:** Added `role="button"`, `tabIndex={0}`, Enter/Space key listeners, visible focus outlines (`focus:ring-2 focus:ring-primary-500 focus:outline-none`), `aria-label` attributes to document cards, quick actions, claims audit toggles, file input, and export buttons.
- **Validation:** Playwright Journey 8, 12, 15, and 16 test keyboard navigation and accessibility locators.

---

### P3-BUG-09: Unrendered Citation Verification Score in Research Workspace
- **Location:** `frontend/src/pages/Research.jsx`
- **Symptom:** LangGraph multi-agent research returns a comprehensive state containing `verification_score` (representing the citation fidelity percentage calculated by `citation_verifier.py`). The frontend displayed the synthesis narrative and citations but omitted the verification fidelity metric.
- **Root Cause:** Missing UI card binding for `result.verification_score`.
- **Resolution:** Added a "Citation Fidelity Score" summary card in the research dossier results view, rendering the percentage value with high/moderate/low color-coded visual indicators and accessible `aria-label`.
- **Validation:** Playwright Journey 14 explicitly verifies that the Citation Fidelity Score card displays with expected score data.

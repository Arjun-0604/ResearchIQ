# ResearchIQ V1.0.0 — Post-Release Comprehensive Bug Audit

**Audit Date:** 2026-12-13
**Mode:** Audit-Only (zero application code modified, zero commits or pushes)
**Repository:** `C:\Users\sri20\Downloads\ai-research-document-agent-main\ai-research-document-agent-main`
**Branch:** `phase-8/final-release-deployment`
**HEAD:** `06f31234d1537f9e122e95924f9d45cc6a0f16e4`

---

## 1. Executive Summary
A comprehensive post-release audit of ResearchIQ V1.0.0 was executed across Git state, backend (`pytest -v`, `ruff check`, `pip-audit`), frontend (`vite build`, Playwright E2E, `npm audit`), Docker runtime, security, and performance. All 281 runnable backend tests, the Vite production build (1761 modules), and all 29 Playwright Chromium E2E tests passed. However, the code and configuration audit identified **1 High (P1)** functional/billing defect (`openrouter/free` overridden to paid `openai/gpt-4o-mini` for all new users and rejected by `ALLOWED_MODELS`), **2 Medium (P2)** issues (obsolete `:free` default model in `docker-compose.yml`, blocking synchronous `open()` in async PDF handlers), **2 Low (P3)** issues (raw `str(exc)` in `/summarize` HTTP 500, Playwright Windows `webServer` teardown hang), and **1 Informational (P4)** item (569 pre-existing Ruff lint warnings and dependency advisories).

- **Overall Verdict:** **FAIL — BUGS FOUND** (due to confirmed P1 defect `BUG-AUD-01` preventing free-tier users from using `openrouter/free` in user-preference-driven endpoints).

---

## 2. Git and Release Verification
- **Branch:** `phase-8/final-release-deployment`
- **HEAD:** `06f31234d1537f9e122e95924f9d45cc6a0f16e4` (matches expected release commit)
- **Remote:** `origin https://github.com/Arjun-0604/ResearchIQ.git`
- **Working Tree:** Only untracked `RESEARCHIQ_V1_RELEASE_FINAL_STATUS.md` (intentionally uncommitted per prior release instructions); `RESEARCHIQ_V1_RELEASE_FINAL_STATUS.md` was preserved untouched.
- **`.gitignore`:** Protects `.env`, `*.db`, `chroma_db/`, `uploads/`, `node_modules/`, `dist/`.

---

## 3. Backend Testing Results
- **Command:** `.\venv\Scripts\python.exe -m pytest -v --tb=short`
- **Result:** **281 passed, 2 skipped, 0 failed, 6 warnings in 238.70s** (exit code `0`).
- **Skipped Tests:** 2 tests in `tests/test_ocr_scanned_pdf.py` skipped on Windows host due to missing `tesseract` and `pdftoppm` on Windows `PATH` (verified inside Docker container).
- **Ruff (`ruff check app tests --statistics`):** **569 pre-existing lint errors** (exit code `1`), including `123 F401`, `111 I001`, `67 UP017`, `62 UP045`, `60 BLE001`, `29 B008`, `11 ASYNC230`, `6 S110`, and **0 `F821` (undefined names)**.

---

## 4. Frontend Testing Results
- **Production Build (`npm.cmd run build`):** **1761 modules** transformed and bundled in `20.50s` (exit code `0`). Note: `pdf.worker.min` (1.27 MB) and `PDFViewerModal` (514.77 kB) exceed Vite's 500 kB chunk warning.
- **Lint Scripts:** None configured in `frontend/package.json`.
- **Playwright E2E (`node node_modules/@playwright/test/cli.js test`):** **29 passed (`ok 1`–`ok 29`), 0 failed** in Chromium. The Vite `webServer` subprocess hung on Windows teardown after `ok 29` completed and was terminated cleanly.

---

## 5. API Testing Results
- Direct backend and NGINX proxy endpoints verified:
  - `GET http://localhost:8000/health` → `200 {"status":"healthy","database":"connected"}`
  - `GET http://localhost/health` → `200 {"status":"healthy","database":"connected"}`
  - `GET http://localhost/` → `200`
  - `GET http://localhost/api/auth/me` (unauthenticated) → `401`
- Defect identified in `POST /api/documents/{document_id}/summarize` (`backend/app/routes/documents.py:79`): returns `f"Failed to generate summary: {str(exc)}"` on unhandled `Exception` (`BUG-AUD-04`).

---

## 6. PDF Processing Results
- Text extraction, corrupted/empty PDF rejection, byte-range streaming (`test_document_streaming.py`), and OCR fallback (`true_scanned_image.pdf` in Docker) verified.
- Defect identified in `backend/app/services/document_service.py:132,379` (`BUG-AUD-03`): synchronous `open()` calls inside async upload and streaming functions (`ASYNC230`).

---

## 7. RAG and Citation Results
- `test_chromadb_retrieval_benchmark.py`, `test_citation_verifier.py` (11/11), `test_document_comparison.py`, `test_rag_evaluation.py`, and `test_phase6_citation_provenance.py` all passed in `pytest -v`.
- `verification_score` consistently normalized to `0–100` across backend and frontend.

---

## 8. LLM Integration Results
- `backend/.env` has `LLM_MODEL=openrouter/free` and `LLM_API_KEY` present.
- **Confirmed P1 Defect (`BUG-AUD-01`):** `ALLOWED_MODELS` in `backend/app/schemas/auth.py` only permits paid models (`openai/gpt-4o-mini`, `anthropic/claude-3.5-haiku`, `meta-llama/llama-3.3-70b-instruct`), causing `auth_service.py` to initialize all new users to `openai/gpt-4o-mini` instead of `settings.LLM_MODEL` (`openrouter/free`).
- **Confirmed P2 Defect (`BUG-AUD-02`):** `docker-compose.yml:13` defaults `LLM_MODEL` to `meta-llama/llama-3.3-70b-instruct:free`, which is no longer in OpenRouter's `:free` catalog.

---

## 9. Authentication and Authorization Results
- `test_auth_flow.py`, `test_auth_service.py`, `test_dependencies.py`, `test_dynamic_multi_tenant_security.py`, `test_jwt_validation.py`, `test_jwt_revocation.py`, and `test_user_settings.py` all passed.
- Persistent `RevokedToken` table, `jti` claims, concurrency-safe `on_conflict_do_nothing()`, user isolation, and restart persistence verified.

---

## 10. Security Audit Results
- JWT validation, bcrypt hashing, SQLAlchemy parameterized queries, `SafePromptStr` prompt injection isolation, path traversal validation, PDF magic-byte validation, security headers, and non-root Docker execution (`appuser` UID `10001`) verified.
- `RateLimiterMiddleware` is process-local (safe for V1 `--workers 1`, documented limitation for multi-worker scaling).
- `documents.py:79` exposes raw `str(exc)` on 500 error (`BUG-AUD-04`).

---

## 11. Database and Persistence Results
- SQLite WAL mode, schema migrations (`_migrate_sqlite_schema`), `RevokedToken` persistence, transaction rollback, and `UserSettings` concurrency (`test_user_settings.py`) all passed.

---

## 12. SSE and Background Task Results
- `test_task_cancellation.py` (including `test_sse_stream_terminates_on_cancelled_state`) passed; `"cancelled"` terminates SSE streams cleanly without infinite `: ping` loops.

---

## 13. Docker Verification
- `ai-research-document-agent-main-backend-1`: `(healthy)`, `0.22%` CPU, `539.7 MiB / 7.581 GiB` RAM, `73` PIDs.
- `ai-research-document-agent-main-frontend-1`: `(healthy)`, `0.00%` CPU, `12.66 MiB / 7.581 GiB` RAM, `13` PIDs.

---

## 14. Performance Measurements
- `GET http://localhost:8000/health`: `266.17 ms`
- `GET http://localhost/health` (NGINX proxy): `18.04 ms`
- `GET http://localhost/` (NGINX static): `11.76 ms`
- Backend full `pytest` (283 collected): `238.70s`
- Frontend `vite build`: `20.50s`

---

## 15. Dependency Audit
- **Backend (`pip-audit`):** **42 known vulnerabilities in 5 packages**, including `chromadb 1.5.9` (`PYSEC-2026-311`, `PYSEC-2026-3813`, `PYSEC-2026-3814`, `PYSEC-2026-3815`), `ecdsa 0.19.2` (`PYSEC-2026-1325`), and `filelock 4.2.6` (`CVE-2026-*`, fix in `4.2.12`/`4.3.0`).
- **Frontend (`npm audit --omit=dev`):** **2 runtime vulnerabilities (1 moderate, 1 high)** in `react-router` / `react-router-dom` (6.x advisories including SSR hydration & open-redirect/ReDoS; ResearchIQ is client-side SPA, not SSR). Dev-only `esbuild <=0.24.2` (moderate) flagged under `vite`.

---

## 16. Confirmed Bugs

### BUG-AUD-01 — `openrouter/free` Overridden to Paid `openai/gpt-4o-mini` for Users
- **Severity:** **P1 — High**
- **Affected Component:** User settings, chat, summarization, comparison, research
- **File / Endpoint:** `backend/app/schemas/auth.py:5-9`, `backend/app/services/auth_service.py:46,158,190,226`, `frontend/src/pages/Settings.jsx:41,301-303`, `PUT /api/auth/settings`
- **Reproduction Steps:** Configure `LLM_MODEL=openrouter/free` in `backend/.env`; register a new user; call `GET /api/auth/settings` or `PUT /api/auth/settings` with `{"default_model": "openrouter/free"}`.
- **Expected Behaviour:** New users inherit `settings.LLM_MODEL` (`openrouter/free`), and users can select `openrouter/free` in Settings.
- **Actual Behaviour:** `auth_service.py` checks `settings.LLM_MODEL in ALLOWED_MODELS` (False) and falls back to `"openai/gpt-4o-mini"`; `PUT /api/auth/settings` returns HTTP `422`; `Settings.jsx` only lists 3 paid models.
- **Evidence:** Direct code inspection of `auth.py`, `auth_service.py`, `Settings.jsx`.
- **Recommended Fix:** Add `"openrouter/free"` (and/or configured `settings.LLM_MODEL` `:free` models) to `ALLOWED_MODELS` and `Settings.jsx` `<select>` options, and update `test_user_settings.py` expectations accordingly.

### BUG-AUD-02 — Obsolete Default `LLM_MODEL` in `docker-compose.yml`
- **Severity:** **P2 — Medium**
- **Affected Component:** Docker Compose default LLM configuration
- **File / Endpoint:** `docker-compose.yml:13`
- **Reproduction Steps:** Run `docker compose` without setting `LLM_MODEL` in `.env`.
- **Expected Behaviour:** Defaults to a currently active free OpenRouter model (`openrouter/free`).
- **Actual Behaviour:** Defaults to `meta-llama/llama-3.3-70b-instruct:free`, which is no longer in OpenRouter's `:free` catalog.
- **Evidence:** `docker-compose.yml:13` and OpenRouter `/api/v1/models` check.
- **Recommended Fix:** Update `docker-compose.yml:13` default to `${LLM_MODEL:-openrouter/free}`.

### BUG-AUD-03 — Blocking Synchronous `open()` in Async PDF Handlers
- **Severity:** **P2 — Medium**
- **Affected Component:** Document upload & PDF streaming
- **File / Endpoint:** `backend/app/services/document_service.py:132,379`
- **Reproduction Steps:** Upload or stream large PDFs concurrently under `uvicorn --workers 1`.
- **Expected Behaviour:** Non-blocking file I/O via `aiofiles` or `asyncio.to_thread()`.
- **Actual Behaviour:** Synchronous `open(file_path, "wb")` and `open(file_path, "rb")` execute directly inside `async` functions (`ruff` `ASYNC230`).
- **Evidence:** `ruff check app --select ASYNC230` and `document_service.py`.
- **Recommended Fix:** Offload file writes/reads to `asyncio.to_thread` or `aiofiles`.

### BUG-AUD-04 — Raw Exception String Exposed in `/summarize` HTTP 500
- **Severity:** **P3 — Low**
- **Affected Component:** Document summarization route
- **File / Endpoint:** `POST /api/documents/{document_id}/summarize` (`backend/app/routes/documents.py:79`)
- **Reproduction Steps:** Trigger an unexpected non-`DocumentSummaryError` exception inside `rag_chain.summarize_document()`.
- **Expected Behaviour:** Log detailed exception server-side and return generic 500 message.
- **Actual Behaviour:** Returns `detail=f"Failed to generate summary: {str(exc)}"` to the client.
- **Evidence:** `backend/app/routes/documents.py:79`.
- **Recommended Fix:** Log `exc` via `logger.exception(...)` and return a generic error message.

### BUG-AUD-05 — Playwright Vite `webServer` Hangs on Windows Teardown
- **Severity:** **P3 — Low**
- **Affected Component:** Frontend E2E test runner on Windows
- **File / Endpoint:** `frontend/playwright.config.js`
- **Reproduction Steps:** Run `node node_modules/@playwright/test/cli.js test` on Windows.
- **Expected Behaviour:** Process exits `0` immediately after test 29 completes.
- **Actual Behaviour:** All 29 tests pass (`ok 1`–`ok 29`), then Vite `webServer` child process hangs until manually killed.
- **Evidence:** Observed during `task-378`.
- **Recommended Fix:** Use explicit process-tree cleanup or `reuseExistingServer` / `kill-port` in Windows E2E wrapper.

---

## 17. Potential Risks (P4 — Informational)
- **Dependency Advisories:** `pip-audit` reports 42 CVEs across 5 packages (`chromadb`, `ecdsa`, `filelock`, etc.); `npm audit --omit=dev` reports 2 advisories in `react-router`.
- **Pre-existing Lint Debt:** 569 Ruff warnings (`123 F401`, `60 BLE001`, `6 S110`, etc.).
- **Single-Worker Rate Limiter:** `RateLimiterMiddleware` is in-memory and process-local (`--workers 1`).
- **Large Frontend Chunks:** `pdf.worker.min` (1.27 MB) and `PDFViewerModal` (514.77 kB).

---

## 18. Skipped and Blocked Tests
- **Skipped:** 2 tests in `backend/tests/test_ocr_scanned_pdf.py` on Windows host (`tesseract`/`pdftoppm` absent on Windows `PATH`; verified inside Docker).
- **Blocked:** None.

---

## 19. Recommended Fixes (Prioritized)
1. **(P1)** Add `"openrouter/free"` to `ALLOWED_MODELS` (`backend/app/schemas/auth.py`) and `Settings.jsx` dropdown; update `test_user_settings.py`.
2. **(P2)** Update `docker-compose.yml:13` default `LLM_MODEL` to `openrouter/free`.
3. **(P2)** Replace blocking `open()` calls in `document_service.py` with `asyncio.to_thread` / `aiofiles`.
4. **(P3)** Sanitize HTTP 500 error message in `backend/app/routes/documents.py:79`.

---

## 20. Overall Release Verdict
**FAIL — BUGS FOUND**
While all 281 runnable backend tests, Vite build, 29 Playwright E2E tests, Docker healthchecks, OCR, and JWT revocation pass, **BUG-AUD-01 (P1)** silently overrides `LLM_MODEL=openrouter/free` to paid `openai/gpt-4o-mini` for all newly registered users and blocks selecting `openrouter/free` in Settings. Recommend fixing `BUG-AUD-01` (and `BUG-AUD-02`–`04`) before final user rollout.

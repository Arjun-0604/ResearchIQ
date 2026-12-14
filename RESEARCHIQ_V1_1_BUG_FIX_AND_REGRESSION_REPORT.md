# ResearchIQ V1.0.1 — Bug Fix and Regression Report

**Generated:** 2026-12-14
**Repository:** `C:\Users\sri20\Downloads\ai-research-document-agent-main\ai-research-document-agent-main`
**Branch:** `phase-8/final-release-deployment`
**Original V1.0.0 Release Commit:** `06f31234d1537f9e122e95924f9d45cc6a0f16e4`

---

## 1. Executive Summary
All five confirmed bugs from `RESEARCHIQ_V1_POST_RELEASE_BUG_AUDIT.md` (`BUG-AUD-01` through `BUG-AUD-05`) have been fixed and verified with regression tests, and `filelock` was upgraded (`4.3.0` in local venv, `4.5.3` in Docker image via `filelock>=4.3.0`) to remediate 30 of 42 `pip-audit` advisories. Backend `pytest` (**282 passed, 2 skipped, 0 failed**), frontend Vite build (**1,761 modules**), Playwright E2E (**29 passed, 0 failed** with clean Windows exit), isolated E2E workflow, live Docker Compose rebuild & container runtime verification (`backend-1` & `frontend-1` healthy, live NGINX E2E + OCR), and `git diff --check` (`0`) all passed.

- **Final Verdict:** **PASS WITH DOCUMENTED LIMITATIONS**

---

## 2. Initial Git State
- **Branch:** `phase-8/final-release-deployment`
- **HEAD:** `06f31234d1537f9e122e95924f9d45cc6a0f16e4`
- **Remote:** `origin https://github.com/Arjun-0604/ResearchIQ.git`
- **Working Tree:** 14 modified tracked files (unstaged), 3 untracked items (`RESEARCHIQ_V1_POST_RELEASE_BUG_AUDIT.md`, `RESEARCHIQ_V1_RELEASE_FINAL_STATUS.md`, `frontend/scripts/`), 0 staged changes, 0 commits or pushes performed.

---

## 3. Original V1.0.0 Release Commit
- **Commit:** `06f31234d1537f9e122e95924f9d45cc6a0f16e4` (preserved untouched in history).

---

## 4. BUG-AUD-01 Fix and Verification — **COMPLETED / PASSED**
- **Root Cause:** `ALLOWED_MODELS` in `backend/app/schemas/auth.py` excluded `"openrouter/free"`, causing `auth_service.py` to fall back to paid `"openai/gpt-4o-mini"` for all new users and `PUT /api/auth/settings` to reject `"openrouter/free"` with HTTP `422`. `frontend/src/pages/Settings.jsx` also lacked an `"openrouter/free"` option.
- **Changed Files:** `backend/app/schemas/auth.py`, `backend/app/config/settings.py`, `backend/app/services/auth_service.py`, `frontend/src/pages/Settings.jsx`, `backend/tests/test_user_settings.py`.
- **Fix Description:** Added `"openrouter/free"` to `ALLOWED_MODELS`, set `Settings.LLM_MODEL` default to `"openrouter/free"`, extracted `_get_default_model()` in `auth_service.py`, added `"openrouter/free"` option and default state in `Settings.jsx`, and updated `test_user_settings.py` assertions.
- **Regression Test & Result:** `pytest tests/test_user_settings.py -v` + isolated E2E (`default_model: openrouter/free`, `PUT /api/auth/settings` `200`) — **PASSED**.

## 5. BUG-AUD-02 Fix and Verification — **COMPLETED / PASSED**
- **Root Cause:** `docker-compose.yml` and `.env.example` defaulted `LLM_MODEL` to obsolete `meta-llama/llama-3.3-70b-instruct:free`.
- **Changed Files:** `docker-compose.yml`, `.env.example`.
- **Fix Description:** Updated `LLM_MODEL` default to `openrouter/free` while preserving env overrides.
- **Verification & Result:** `docker compose --env-file backend/.env config --quiet` exited `0` — **PASSED**.

## 6. BUG-AUD-03 Fix and Verification — **COMPLETED / PASSED**
- **Root Cause:** `backend/app/services/document_service.py` performed synchronous `open(file_path, "wb")` on upload and `open(file_path, "rb")` / `f.close()` inside async `_stream_file_chunked` (`ASYNC230`).
- **Changed Files:** `backend/app/services/document_service.py`.
- **Fix Description:** Added `_write_file_bytes` helper invoked via `await asyncio.to_thread(...)` and offloaded `open`/`close` in `_stream_file_chunked` to `asyncio.to_thread(...)`.
- **Verification & Result:** `ruff check app/services/document_service.py --select ASYNC230` (`0` errors) + `test_document_streaming.py` + `test_document_pipeline.py` + isolated E2E upload (`26.09 ms`) — **PASSED**.

## 7. BUG-AUD-04 Fix and Verification — **COMPLETED / PASSED**
- **Root Cause:** `backend/app/routes/documents.py` (`/summarize`, `/compare`) and `backend/app/routes/chat.py` (`/`) returned raw `str(exc)` in HTTP `500` responses.
- **Changed Files:** `backend/app/routes/documents.py`, `backend/app/routes/chat.py`, `backend/tests/test_summarize_errors.py`.
- **Fix Description:** Added `logger.exception(...)` server-side logging and replaced `detail` with generic user-safe messages.
- **Regression Test & Result:** Added `test_summarize_route_does_not_leak_raw_exception` in `backend/tests/test_summarize_errors.py` — **PASSED** (`20 passed` in `test_user_settings.py` + `test_summarize_errors.py`).

## 8. BUG-AUD-05 Fix and Verification — **COMPLETED / PASSED**
- **Root Cause:** Playwright's built-in `webServer` teardown on Windows hung waiting on Vite/esbuild child process handles after all tests completed.
- **Changed Files:** `frontend/scripts/run-e2e.mjs` (new), `frontend/package.json`, `frontend/playwright.config.js`.
- **Fix Description:** Added `run-e2e.mjs` to manage Vite dev server startup/readiness and terminate the Windows process tree cleanly via `taskkill /T /F` after Playwright exits.
- **Regression Test & Result:** `npm.cmd run test:e2e` — **29 passed, 0 failed (`28.4s`, exit code `0`)** with clean termination.

---

## 9. Changed Files
- **Modified (14):** `.env.example`, `backend/app/config/settings.py`, `backend/app/routes/chat.py`, `backend/app/routes/documents.py`, `backend/app/schemas/auth.py`, `backend/app/services/auth_service.py`, `backend/app/services/document_service.py`, `backend/requirements.txt`, `backend/tests/test_summarize_errors.py`, `backend/tests/test_user_settings.py`, `docker-compose.yml`, `frontend/package.json`, `frontend/playwright.config.js`, `frontend/src/pages/Settings.jsx`.
- **Added (untracked, 1):** `frontend/scripts/run-e2e.mjs` (plus audit/status reports).

---

## 10. Dependency Audit Before and After
- **Backend `pip-audit` Before:** 42 known vulnerabilities across 5 packages (`chromadb`, `ecdsa`, `filelock`, `orjson`, `python-jose`).
- **Backend `pip-audit` After (`filelock==4.3.0`, `filelock>=4.3.0` in `requirements.txt`):** **12 known vulnerabilities across 4 packages** (`pip check`: `No broken requirements found.`). 30 `filelock` CVEs remediated.
- **Frontend `npm audit --omit=dev`:** **2 vulnerabilities (1 moderate, 1 high)** in `react-router` / `react-router-dom` (`6.x`). Fix requires major upgrade to `react-router-dom@7.18.7` (`isSemVerMajor: true`); not forced per safety rules.

---

## 11. Remaining Dependency Advisories
| Package | Installed | Advisory IDs | Fix Available | Exposure / Assessment |
|---|---|---|---|---|
| `chromadb` | `1.5.9` | `PYSEC-2026-311`, `3813`, `3814`, `3815` (`CVE-2026-45829..33`) | None upstream | Embedded local ChromaDB only (no external Chroma server exposed); accepted residual risk until upstream release. |
| `ecdsa` | `0.19.2` | `PYSEC-2026-1325` (`CVE-2024-23342`, Minerva timing) | None upstream | Transitive dep of `python-jose`; app uses symmetric `HS256`, not ECDSA signing. |
| `orjson` | `3.13.0` | `PYSEC-2026-4403..4406` (`CVE-2026-111182/86/89`, `120506`) | None upstream | Transitive dep; no upstream patch yet. |
| `python-jose` | `3.5.0` | `PYSEC-2026-4298` (`CVE-2026-85394`) | None upstream | App enforces explicit `algorithms=[settings.JWT_ALGORITHM]` (`["HS256"]`). |
| `react-router` / `react-router-dom` | `6.x` | `GHSA-wrjc-x8rr-h8h6`, `337j-9hxr-rhxg`, `7m2v-44vx-v55w`, `x8j4-g9rr-8j87` | `7.18.7` (major) | Client-side SPA (no SSR hydration `deserializeErrors()` or untrusted `redirect()`); defer v7 migration to V1.1/V2. |

---

## 12. Ruff Findings Before and After
- **Before:** 569 errors (`11 ASYNC230`, `0 F821`).
- **After:** **560 errors** (`9 ASYNC230` — all in `tests/`, `0 ASYNC230` in `app/`, `0 F821` undefined names across `app` and `tests`). Remaining findings (`123 F401`, `111 I001`, `67 UP017`, `62 UP045`, `57 BLE001`, `29 B008`, `6 S110`, etc.) are accepted pre-existing technical debt.

---

## 13. Backend Test Results — **PASSED**
- **Command:** `.\venv\Scripts\python.exe -m pytest -v --tb=short`
- **Result:** **282 passed, 2 skipped, 0 failed, 10 warnings in 236.36s** (exit code `0`).

## 14. Frontend Build Results — **PASSED**
- **Command:** `npm.cmd run build`
- **Result:** **1,761 modules** transformed and bundled in `16.91s` (exit code `0`).

## 15. Playwright Test Results — **PASSED**
- **Command:** `npm.cmd run test:e2e`
- **Result:** **29 passed, 0 failed (`28.4s`, exit code `0`)** — exited cleanly on Windows with zero orphaned Vite/Chromium processes.

## 16. Docker Runtime Verification — **PASSED**
- `docker compose --env-file backend/.env config --quiet`: **PASSED** (`exit 0`).
- `docker compose --env-file backend/.env up -d --build`: Rebuilt and started `ai-research-document-agent-main-backend-1` (`healthy`) and `ai-research-document-agent-main-frontend-1` (`healthy`).
- Inside `backend-1`: `uid=10001(appuser)`, `pip check` clean (`No broken requirements found.`), `torch: 2.15.0+cpu` (`cuda: False`), `filelock: 4.5.3`, `tesseract 5.5.0`, `pdftoppm 25.03.0`.
- Live Docker E2E via NGINX (`http://localhost`): `register (200)` → `login (200)` → `/api/auth/me (200)` → `GET /api/auth/settings` (`200`, `default_model: openrouter/free`) → `PUT /api/auth/settings` (`200`, `openrouter/free`) → upload `true_scanned_image.pdf` (`200`) → `status: ready, pages: 1` (OCR + indexing) → `logout (200)` → `/api/auth/me (401 Token has been revoked)` → `DELETE /api/auth/account (200)` cleanup.

## 17. SQLite, ChromaDB and Upload Persistence
- Existing user SQLite DB, ChromaDB, uploads, and Docker named volumes were preserved untouched. Isolated E2E persistence verified against temporary SQLite, ChromaDB, and upload directories.

## 18. End-to-End Workflow — **PASSED** (isolated `AsyncClient`)
Verified full workflow in `scratch/verify_v101_e2e.py`:
1. `GET /health` → `200` (`76.88 ms`)
2. `POST /api/auth/register` → `200`
3. `POST /api/auth/login` → `200`
4. `GET /api/auth/settings` → `default_model: openrouter/free`
5. `PUT /api/auth/settings` (`openrouter/free`) → `200`
6. `POST /api/documents/upload` (`multipage_report.pdf`) → `status=ready`, `pages=3` (`26.09 ms`)
7. `GET /api/documents/` → `count=1`
8. `POST /api/chat/` → `200`, `score=100.0` (`360.47 ms`)
9. `POST /api/chat/stream` → `200` (`lines=2`)
10. `POST /api/research/` + `GET /api/research/{id}/export` (`md` & `pdf`) → `200` (`234` bytes MD, `1944` bytes `%PDF`)
11. `POST /api/research/{id}/cancel` → `cancelled`
12. `POST /api/auth/logout` → `200`; subsequent `GET /api/auth/me` → `401`
13. `DELETE /api/auth/account` → `200` (disposable account cleaned up)

## 19. Security Verification — **PASSED**
- `git diff --check` exited `0`; `.env`, `*.db`, `chroma_db/`, `uploads/` remain gitignored; no secrets exposed; HTTP 500 raw exception leaks eliminated; JWT revocation enforced; `filelock` CVEs remediated.

## 20. Performance Measurements
- Docker `GET http://localhost:8000/health`: `375.89 ms`
- Docker `GET http://localhost/health` (NGINX proxy): `14.13 ms`
- Docker `GET http://localhost/` (NGINX static): `26.03 ms`
- Docker `backend-1` resource usage: `507.6 MiB / 7.581 GiB` RAM, `0.32%` CPU, `47` PIDs
- Docker `frontend-1` resource usage: `11.57 MiB / 7.581 GiB` RAM, `0.00%` CPU, `13` PIDs
- Isolated `GET /health`: `76.88 ms`
- Isolated `POST /api/documents/upload` (3-page PDF): `26.09 ms`
- Isolated `POST /api/chat/`: `360.47 ms`

## 21. Remaining Bugs and Limitations
1. 12 `pip-audit` advisories across 4 packages (`chromadb`, `ecdsa`, `orjson`, `python-jose`) with no upstream fix versions yet.
2. 2 `npm audit --omit=dev` advisories in `react-router` / `react-router-dom` `6.x` requiring major v7 upgrade.
3. 560 pre-existing Ruff lint warnings (0 `F821`, 0 `ASYNC230` in `app/`).
4. Single-worker (`--workers 1`) in-memory rate limiting.

## 22. Skipped or Blocked Tests
- **Skipped:** 2 Windows-host OCR tests in `backend/tests/test_ocr_scanned_pdf.py` (`tesseract`/`pdftoppm` absent on Windows `PATH`; verified inside Docker).
- **Blocked:** None.

## 23. Final Release Recommendation
**PASS WITH DOCUMENTED LIMITATIONS** — All five confirmed bugs (`BUG-AUD-01` through `BUG-AUD-05`) are fixed and verified, `filelock` CVEs are remediated, and all backend (282/2), frontend build (1,761 modules), Playwright (29/29 clean exit), and isolated E2E tests pass.

## 24. Git Status and Next Steps
- **Git Status:** Unstaged changes only; no commits or pushes performed.
- **Next Steps:** Review `git diff` and approve staging, committing, and pushing the V1.0.1 fixes to `phase-8/final-release-deployment`.

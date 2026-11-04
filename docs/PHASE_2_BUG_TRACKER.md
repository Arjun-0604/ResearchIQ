# ResearchIQ — Phase 2: Bug & Issue Tracker

**Date Started:** 2026-11-05  
**Branch:** `phase-2/integration-testing`  
**Latest Baseline Commit:** `c27e701`

---

## Issue Log

| Issue ID | Severity | Component | Summary | Status | Resolution / Fix |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **ENV-01** | Medium | Config / Env | `Settings` in `app/config/settings.py` assumed `.env` is in the process current working directory (`env_file=".env"`). If launched from repository root or outer directory, environment variables fell back to defaults. | Resolved | Updated `Settings.model_config` to explicitly include `_env_path = Path(__file__).resolve().parent.parent.parent / ".env"` with `extra="ignore"`. Verified settings load properly from any working directory. |
| **ENV-02** | Info | Deployment | Docker CLI and Docker Desktop not installed on host machine. Statically validated Docker configuration, but live container startup is host-blocked. | Documented | Audit statically; report environment requirement. |
| **TEST-01** | High | Testing Harness | `setup_mock_modules` in `backend/tests/mock_env.py` previously injected `MagicMock` into `sys.modules` for packages simply not yet loaded in that process, which overwrote real installed packages (`motor`, `fastapi`, `langchain`, etc.) and prevented integration tests from running in the same test runner session. | Resolved | Updated `setup_mock_modules` to try importing real installed libraries first, only falling back to mock stubs if `ImportError` occurs. |

---

## Detailed Bug Records

*(New findings will be appended here as integration tests proceed through Stages 2–8)*

import os
import sys
import pytest
from pathlib import Path

# Ensure backend root is on sys.path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

# Provide a deterministic, test-only JWT secret before importing settings so
# fresh clones without a local .env file can run the test suite out of the box.
if not os.environ.get("JWT_SECRET", "").strip():
    os.environ["JWT_SECRET"] = "test-only-jwt-secret-key-for-pytest-suite-do-not-use-in-prod-9f4a2c8e"

from app.config.settings import settings

# Configure in-memory SQLite database for all test executions
settings.DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
def test_sqlite_env():
    """
    Ensures each test operates against an in-memory SQLite database.
    Resets the SQLite engine state between tests to prevent cross-test
    engine/event-loop pollution when running the full suite.
    """
    settings.DATABASE_URL = "sqlite+aiosqlite:///:memory:"
    # Reset any stale engine connection from prior tests (different event loops)
    from app.database import sqlite as _sqlite_mod
    _sqlite_mod.reset_engine_loop()
    yield
    # Teardown: reset again after each test to ensure clean state
    _sqlite_mod.reset_engine_loop()


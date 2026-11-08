import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config.settings import settings
from app.database.sqlite import init_db, close_db, is_database_connected

logger = logging.getLogger(__name__)

from app.routes.auth import router as auth_router
from app.routes.documents import router as document_router
from app.routes.chat import router as chat_router
from app.routes.research import router as research_router
from app.ai.reranker import init_reranker, shutdown_reranker
from app.middleware.security import SecurityHeadersMiddleware, RateLimiterMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Initialize SQLite database schema and connection
    await init_db()
    # Phase 4: Pre-warm Cross-Encoder reranker asynchronously
    init_reranker()
    # Phase 8 (Audit Finding F-04): Verify single-worker constraint with in-memory rate limiting
    if settings.SERVER_WORKERS > 1 and settings.RATE_LIMIT_STORAGE == "memory" and settings.RATE_LIMIT_ENABLED:
        logger.warning(
            "F-04 DEPLOYMENT WARNING: Application configured with %d workers while RATE_LIMIT_STORAGE='memory'. "
            "In-memory rate limiting is process-isolated and will not synchronize across workers. "
            "Single-worker operation is recommended, or configure Redis for distributed rate limiting.",
            settings.SERVER_WORKERS
        )
    try:
        yield
    finally:
        # Phase 4: Cleanly shut down reranker worker threads
        shutdown_reranker()
        # Shutdown: Cleanly close SQLite engine
        await close_db()


app = FastAPI(
    title="ResearchIQ (DocuMind AI) – AI-Powered Research Document Assistant",
    description="Enterprise AI document intelligence, retrieval-augmented question answering, and autonomous research platform.",
    version="1.1.0",
    lifespan=lifespan,
)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimiterMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(document_router)
app.include_router(chat_router)
app.include_router(research_router)


@app.get("/health")
async def health_check():
    db_ok = is_database_connected()
    return {
        "status": "healthy" if db_ok else "degraded",
        "database": "connected" if db_ok else "disconnected",
    }

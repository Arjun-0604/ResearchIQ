# ResearchIQ — Production Deployment Guide
**Document Version:** 1.0.0 (Phase 8 Production Release)
**Target Application:** ResearchIQ — AI Research Document Agent
**Last Updated:** November 2026

> [!IMPORTANT]
> **Production Readiness Qualification:**
> **ResearchIQ Version 1 — Development Complete, GitHub Published, Local Runtime Verified. External LLM and Docker Runtime Verification Pending.**
>
> - **Local Runtime Verification (Nov 8, 2026):** Verified live FastAPI backend (port 8000), Vite frontend (port 5173), healthchecks, user authentication, PDF streaming, and Playwright browser citation provenance.
> - **Docker Container Runtime Status:** **NOT VERIFIED — DOCKER IMAGE BUILD AND CONTAINER RUNTIME NOT EXECUTED.** Docker configurations are authored and linted, but runtime container build and execution have not been executed on a Docker host.
> - **OpenRouter Live LLM Status:** **NOT VERIFIED IN THIS RELEASE AUDIT — LIVE EXTERNAL LLM REQUEST NOT EXECUTED.** External LLM requests were gated offline to preserve API credits.

---

## 1. Architectural Overview & Hosting Requirements

ResearchIQ combines a modern reactive client interface with an asynchronous agentic retrieval and verification backend:
- **Frontend:** React 18 SPA built with Vite, served via an optimized NGINX Alpine reverse proxy container.
- **Backend:** Python 3.12 FastAPI ASGI application powered by Uvicorn.
- **Relational Metadata:** SQLite 3 with Write-Ahead Logging (WAL) enabled, managed via SQLAlchemy async ORM (`aiosqlite`).
- **Vector Storage:** Local ChromaDB persistent vectorstore using 384-dimensional dense embeddings (`all-MiniLM-L6-v2`) with user-isolated collections.
- **Document Storage:** Local filesystem storage for uploaded research PDFs with UUID prefixing and path traversal neutralization.

```
 Internet (HTTPS / Port 443)
              │
              ▼
   ┌──────────────────────────────────────────────┐
   │ Reverse Proxy (NGINX / Caddy / Traefik)      │
   │ TLS Termination, Compression, Security Hdr  │
   └──────┬────────────────────────────────┬──────┘
          │ /                              │ /api/ & /health
          ▼                                ▼
   ┌───────────────────────┐      ┌───────────────────────────────┐
   │ Frontend Container    │      │ Backend Container (FastAPI)   │
   │ NGINX Static (Port 80)│      │ Uvicorn Worker (Port 8000)    │
   └───────────────────────┘      └───────┬──────────────┬────────┘
                                          │              │
                   ┌──────────────────────┴──────┐       │
                   ▼                             ▼       ▼
         ┌───────────────────┐         ┌─────────────────────────┐
         │ Persistent Volume │         │ External LLM Provider   │
         │ • /app/data (DB)  │         │ OpenRouter / OpenAI API │
         │ • /app/chroma_db  │         │ (Stateless HTTPS REST)  │
         │ • /app/uploads    │         └─────────────────────────┘
         └───────────────────┘
```

---

## 2. Persistent Storage Constraints

> [!CRITICAL]
> **Persistent Block Storage is Mandatory:**
> ResearchIQ utilizes embedded local state engines (SQLite WAL mode and ChromaDB vector files) alongside uploaded PDF documents.
>
> - **Incompatible Hosting:** Ephemeral serverless platforms (e.g., standard Vercel, AWS Lambda, AWS Fargate without EFS, or Cloud Run without GCS/NFS mounts) will cause total data loss upon container recycle or scale-down.
> - **Compatible Hosting:** VPS instances with persistent SSDs (DigitalOcean Droplet, Hetzner Cloud, AWS EC2 / Lightsail) or PaaS platforms supporting persistent volume mounts (Render Web Service with Disk, Railway with Volume, Fly.io with Fly Volumes).

---

## 3. Recommended Hosting Options

### Option A: Single VPS with Docker Compose (Recommended)
- **Cost:** \$5 – \$12 / month (e.g., 2 vCPU, 4GB RAM, 40GB NVMe SSD).
- **Pros:** Full control over persistent disks, zero multi-process SQLite lock contention, native Docker Compose support, easily paired with Caddy for automatic HTTPS.
- **Best for:** Self-hosted production deployments, private lab infrastructure, cost predictability.

### Option B: Render / Railway with Persistent Volume
- **Cost:** \$7 – \$15 / month.
- **Pros:** Managed platform, automated git-push deployments, managed SSL certificates.
- **Configuration:** Attach a persistent disk (minimum 10GB) mounted to `/app/data`, `/app/chroma_db`, and `/app/uploads`.

---

## 4. Environment Variables Reference

| Variable | Required | Default / Example | Purpose & Security Note |
| :--- | :--- | :--- | :--- |
| `JWT_SECRET` | **Yes** | `[32-byte hex]` | Secret signing key for HMAC-SHA256 user authentication tokens. Never use fallback strings. |
| `LLM_API_KEY` | **Yes** | `sk-or-v1-...` | API authorization key for OpenRouter or OpenAI-compatible inference. |
| `LLM_BASE_URL` | No | `https://openrouter.ai/api/v1` | Base URL for LLM provider API. |
| `LLM_MODEL` | No | `meta-llama/llama-3.3-70b-instruct:free` | Model identifier for summarization, chat RAG, and LangGraph workflows. |
| `DATABASE_URL` | No | `sqlite+aiosqlite:////app/data/researchiq.db` | Async SQLAlchemy database connection string. |
| `DATA_DIRECTORY` | No | `/app/data` | Filesystem path for SQLite database file and WAL logs. |
| `CHROMA_PERSIST_DIRECTORY` | No | `/app/chroma_db` | Persistent directory for ChromaDB vector embeddings. |
| `UPLOAD_DIRECTORY` | No | `/app/uploads` | Persistent directory for indexed PDF documents. |
| `RATE_LIMIT_ENABLED` | No | `true` | Sliding-window defensive rate limiting on auth, uploads, and inference. |
| `NLI_ENABLED` | No | `true` | Enables DeBERTa-v3 cross-encoder NLI verification for claims. |
| `NLI_MODEL` | No | `cross-encoder/nli-deberta-v3-small` | Hugging Face model identifier for NLI entailment classification. |
| `CORS_ORIGINS` | No | `http://localhost:5173,http://localhost:80` | Comma-separated list of authorized HTTP origins for web clients. |
| `VITE_API_URL` | No | `http://localhost:8000` | Frontend API target gateway URL. |

---

## 5. Deployment Step-by-Step Instructions

### 5.1 Docker Compose Deployment (Production)

1. **Clone repository and enter project root:**
   ```bash
   git clone https://github.com/Arjun-0604/ResearchIQ.git
   cd ResearchIQ
   ```

2. **Generate production JWT Secret:**
   ```bash
   python3 -c "import secrets; print(secrets.token_hex(32))"
   ```

3. **Create root `.env` file:**
   ```bash
   cp .env.example .env
   # Edit .env and paste your generated JWT_SECRET and LLM_API_KEY
   nano .env
   ```

4. **Build and launch containers in detached mode:**
   ```bash
   docker compose up -d --build
   ```

5. **Verify service health:**
   ```bash
   # Check container status and healthchecks
   docker compose ps

   # Probe backend healthcheck endpoint
   curl -f http://localhost:8000/health
   # Expected response: {"status": "healthy", "database": "connected"}

   # Inspect container logs
   docker compose logs -f backend
   ```

---

## 6. Backup and Disaster Recovery

### 6.1 Safe SQLite WAL Backup
SQLite databases in WAL mode must not be copied while an active write transaction is flushing. Use the safe online vacuum or CLI backup API:
```bash
# Run online safe backup within the backend container
docker compose exec backend python3 -c "
import sqlite3
src = sqlite3.connect('/app/data/researchiq.db')
dst = sqlite3.connect('/app/data/backup_researchiq.db')
src.backup(dst)
dst.close()
src.close()
print('Safe SQLite backup completed.')
"
```

### 6.2 Full Volume Archive
To take an off-site snapshot of all application state:
```bash
BACKUP_DATE=$(date +%Y%m%d_%H%M%S)
tar -czvf "researchiq_backup_${BACKUP_DATE}.tar.gz" \
    -C /var/lib/docker/volumes/ai-research-document-agent-main_backend_data/_data . \
    -C /var/lib/docker/volumes/ai-research-document-agent-main_backend_uploads/_data . \
    -C /var/lib/docker/volumes/ai-research-document-agent-main_backend_chroma/_data .
```

### 6.3 Restoration Procedure
1. Stop the application containers: `docker compose down`
2. Extract the backup archive into the respective volume mount paths.
3. Verify permissions: ensure all files are readable by UID 10001 (`appuser`).
4. Restart containers: `docker compose up -d`
5. Verify health: `curl http://localhost:8000/health`

---

## 7. Production Security Checklist

- [x] **Non-Root Container:** Backend container executes under unprivileged UID `10001` (`appuser`).
- [x] **No Baked Secrets:** `.dockerignore` files prevent `.env` and credential files from entering image layers.
- [x] **Defensive HTTP Headers:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`.
- [x] **Rate Limiting:** Sliding-window rate limiter enabled by default on authentication and generation endpoints.
- [x] **Delimiter Sanitization:** XML delimiters in untrusted documents and web evidence are neutralized against prompt injection.
- [x] **Path Traversal Protection:** Uploaded filenames stripped of traversal tokens and isolated by UUID.
- [x] **Bcrypt Boundary Validation:** Passwords exceeding 72 UTF-8 bytes are rejected prior to hashing.
- [x] **Cross-Tenant IDOR Guard:** All document retrieval and research queries enforced by `user_id` ownership constraints.
- [x] **Content Security Policy (CSP):** Restrictive CSP configured across NGINX and ASGI middleware, accommodating PDF.js web workers.
- [x] **Background Task Cancellation:** Explicit cancellation endpoint releases resources upon user abort.

---

## 8. Multi-Worker Scaling & Telemetry Migrations

### 8.1 Rate Limiting & Multi-Worker Prerequisites (Audit Finding F-04)
By default, the backend container runs with a single ASGI worker (`SERVER_WORKERS=1`, `--workers 1`). This is because the sliding-window rate limiter stores request timestamps in application process memory:
- **Single-Worker Operation:** Standard deployment mode. High async concurrency is handled via Python's asyncio event loop.
- **Horizontal Scaling Prerequisite:** To scale horizontally across multiple Uvicorn workers or container replicas, operators must:
  1. Provision a shared Redis instance (e.g. AWS ElastiCache, Redis Cloud, or a containerized Redis instance).
  2. Set `REDIS_URL=redis://:<password>@<redis_host>:6379/0` and `RATE_LIMIT_STORAGE=redis` in backend environment variables.
  3. Configure `RATE_LIMIT_TRUSTED_PROXIES` with reverse-proxy CIDRs/IPs so client IP extraction is not vulnerable to forged `X-Forwarded-For` headers.

### 8.2 Additive Database Migration Procedure (Audit Finding F-02)
To apply the additive token telemetry schema migration on existing installations:
```bash
# Execute safe additive migration
python -c "
import asyncio
from app.database.sqlite import init_db, get_engine
from app.database.migrations.add_telemetry import upgrade

async def run():
    await init_db()
    async with get_engine().begin() as conn:
        await upgrade(conn)
    print('Telemetry schema migration completed successfully.')

asyncio.run(run())
"
```

### 8.3 Content Security Policy Directives (Audit Finding F-06)
Both NGINX and the FastAPI ASGI application emit strict Content-Security-Policy headers:
- `default-src 'self';`
- `script-src 'self';` (Production NGINX and production ASGI enforce `'self'` without `'unsafe-inline'`)
- `style-src 'self' 'unsafe-inline';`
- `img-src 'self' data: blob:;`
- `font-src 'self' data:;`
- `connect-src 'self' https://unpkg.com;`
- `worker-src 'self' blob:;`
- `object-src 'none';`
- `frame-ancestors 'none';`

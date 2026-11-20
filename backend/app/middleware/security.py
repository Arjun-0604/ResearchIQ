import time
import asyncio
from typing import Dict, List
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response, JSONResponse

from app.config.settings import settings


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Appends defensive HTTP security headers to all outbound responses:
    - X-Content-Type-Options: nosniff
    - X-Frame-Options: DENY
    - Referrer-Policy: strict-origin-when-cross-origin
    - X-XSS-Protection: 1; mode=block
    - Content-Security-Policy (CSP - Audit Finding F-06)
    """
    async def dispatch(self, request: Request, call_next):
        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-XSS-Protection"] = "1; mode=block"

        is_dev = getattr(settings, "ENVIRONMENT", "production").lower() in ("development", "dev", "local")
        connect_src = "connect-src 'self' http://localhost:8000 ws://localhost:5173 https://unpkg.com;" if is_dev else "connect-src 'self' https://unpkg.com;"
        script_src = "script-src 'self' 'unsafe-inline';" if is_dev else "script-src 'self';"

        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            f"{script_src} "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; "
            "font-src 'self' data:; "
            f"{connect_src} "
            "worker-src 'self' blob:; "
            "object-src 'none'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self';"
        )
        return response


# Rate limiting rules: (method, path_prefix) -> (max_requests, window_seconds)
RATE_LIMIT_RULES = [
    (("POST", "/api/auth/login"), (5, 60)),
    (("POST", "/api/auth/register"), (5, 60)),
    (("POST", "/api/documents/upload"), (10, 60)),
    (("POST", "/api/chat"), (20, 60)),
    (("POST", "/api/research"), (20, 60)),
]

# In-memory storage: key -> list of float timestamps
_rate_limit_records: Dict[str, List[float]] = {}
_lock = asyncio.Lock()


def reset_rate_limits():
    """Utility to clear rate limit state for unit tests."""
    global _rate_limit_records
    _rate_limit_records.clear()


class RateLimiterMiddleware(BaseHTTPMiddleware):
    """
    In-memory sliding-window rate limiting middleware.
    Protects authentication, upload, and LLM-generation endpoints against abuse and DoS.
    Returns HTTP 429 with Retry-After header when threshold is breached.
    """
    async def dispatch(self, request: Request, call_next):
        if not getattr(settings, "RATE_LIMIT_ENABLED", True):
            return await call_next(request)
        method = request.method
        path = request.url.path.rstrip("/")

        # Check if the requested route matches any rate-limited rule
        matched_rule = None
        for (rule_method, rule_path), rule_limits in RATE_LIMIT_RULES:
            if method == rule_method and (path == rule_path or path.startswith(rule_path + "/")):
                # Ensure we don't accidentally limit SSE events or GET endpoints
                if path.endswith("/events") or path.endswith("/export") or path.endswith("/stats"):
                    continue
                matched_rule = rule_limits
                break

        if not matched_rule:
            return await call_next(request)
        max_requests, window_seconds = matched_rule

        # Identify client with trusted proxy spoofing protection (F-04)
        direct_ip = request.client.host if request.client else "unknown"
        trust_proxy = getattr(settings, "TRUST_PROXY_HEADERS", False)
        trusted_proxies = getattr(settings, "trusted_proxies_list", ["127.0.0.1", "::1"])

        if trust_proxy or direct_ip in trusted_proxies:
            forwarded = request.headers.get("x-forwarded-for")
            real_ip = request.headers.get("x-real-ip")
            if forwarded:
                client_ip = forwarded.split(",")[0].strip()
            elif real_ip:
                client_ip = real_ip.strip()
            else:
                client_ip = direct_ip
        else:
            # Untrusted direct client: NEVER trust client-supplied forwarded headers to prevent spoofing
            client_ip = direct_ip

        auth_header = request.headers.get("authorization", "")
        client_identifier = f"{auth_header[-16:]}" if len(auth_header) > 20 else client_ip
        storage_key = f"{method}:{path}:{client_identifier}"

        now = time.time()
        cutoff = now - window_seconds

        async with _lock:
            timestamps = _rate_limit_records.get(storage_key, [])
            # Prune timestamps outside the active sliding window
            timestamps = [ts for ts in timestamps if ts > cutoff]

            if len(timestamps) >= max_requests:
                oldest_in_window = timestamps[0]
                retry_after = max(1, int(oldest_in_window + window_seconds - now))
                return JSONResponse(
                    status_code=429,
                    content={
                        "detail": f"Rate limit exceeded. Maximum {max_requests} requests per {window_seconds}s allowed."
                    },
                    headers={"Retry-After": str(retry_after)},
                )

            timestamps.append(now)
            _rate_limit_records[storage_key] = timestamps

            # Opportunistic cleanup if records dictionary grows very large
            if len(_rate_limit_records) > 5000:
                for k in list(_rate_limit_records.keys()):
                    _rate_limit_records[k] = [ts for ts in _rate_limit_records[k] if ts > cutoff]
                    if not _rate_limit_records[k]:
                        del _rate_limit_records[k]

        return await call_next(request)

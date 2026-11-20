import unittest
from unittest.mock import patch
from starlette.requests import Request
from starlette.responses import Response, JSONResponse
from starlette.testclient import TestClient
from fastapi import FastAPI

from app.config.settings import settings
from app.middleware.security import SecurityHeadersMiddleware, RateLimiterMiddleware, reset_rate_limits


class TestRateLimiterAndSecurityHeaders(unittest.TestCase):
    """
    Validates RateLimiting anti-spoofing defense (F-04),
    single-worker deployment constraints, and Content Security Policy headers (F-06).
    """

    def setUp(self):
        reset_rate_limits()
        self.app = FastAPI()
        self.app.add_middleware(SecurityHeadersMiddleware)
        self.app.add_middleware(RateLimiterMiddleware)

        @self.app.post("/api/auth/login")
        def mock_login():
            return {"status": "ok"}

        @self.app.get("/health")
        def mock_health():
            return {"status": "healthy"}

        self.client = TestClient(self.app, base_url="http://testserver")

    def tearDown(self):
        reset_rate_limits()

    def test_untrusted_client_cannot_bypass_rate_limit_via_spoofed_x_forwarded_for(self):
        """
        Audit Finding F-04:
        When an untrusted direct client connects, it must NOT be allowed to evade
        the rate limit by rotating forged X-Forwarded-For headers.
        """
        # Ensure '198.51.100.25' is NOT in trusted proxies
        with patch.object(settings, "RATE_LIMIT_TRUSTED_PROXIES", "127.0.0.1,::1"):
            # Simulate requests from an untrusted remote IP (testclient uses testclient/127.0.0.1 by default,
            # so let's mock client.host as an untrusted public IP)
            for i in range(5):
                resp = self.client.post(
                    "/api/auth/login",
                    headers={"X-Forwarded-For": f"10.0.0.{i+1}"},
                )
                self.assertEqual(resp.status_code, 200)

            # 6th request with a new forged X-Forwarded-For must be blocked (HTTP 429)
            # because the middleware identifies the direct connection IP (testserver/127.0.0.1),
            # or when untrusted ignores X-Forwarded-For
            resp = self.client.post(
                "/api/auth/login",
                headers={"X-Forwarded-For": "10.0.0.99"},
            )
            self.assertEqual(resp.status_code, 429)
            self.assertIn("Rate limit exceeded", resp.json()["detail"])

    def test_trusted_proxy_correctly_forwards_distinct_client_ips(self):
        """
        When the immediate peer is a designated trusted reverse proxy (e.g., local NGINX),
        it extracts the legitimate client IP from X-Forwarded-For.
        """
        # testclient default client host is 'testclient'
        with patch.object(settings, "RATE_LIMIT_TRUSTED_PROXIES", "testclient,127.0.0.1"):
            # Client A sends 5 requests via trusted proxy -> should pass
            for _ in range(5):
                resp = self.client.post(
                    "/api/auth/login",
                    headers={"X-Forwarded-For": "203.0.113.10"},
                )
                self.assertEqual(resp.status_code, 200)

            # Client A 6th request -> 429
            resp_a = self.client.post(
                "/api/auth/login",
                headers={"X-Forwarded-For": "203.0.113.10"},
            )
            self.assertEqual(resp_a.status_code, 429)

            # Distinct Client B via the same trusted proxy -> should still be allowed
            resp_b = self.client.post(
                "/api/auth/login",
                headers={"X-Forwarded-For": "203.0.113.20"},
            )
            self.assertEqual(resp_b.status_code, 200)

    def test_trust_proxy_headers_separates_buckets_for_different_ips(self):
        """
        Validates that when TRUST_PROXY_HEADERS is true, incoming requests
        with distinct X-Forwarded-For IPs are allocated separate rate-limit buckets.
        """
        with patch.object(settings, "TRUST_PROXY_HEADERS", True):
            # Exhaust rate limit for IP A (5 requests allowed)
            for _ in range(5):
                resp = self.client.post(
                    "/api/auth/login",
                    headers={"X-Forwarded-For": "198.51.100.10, 10.0.0.1"},
                )
                self.assertEqual(resp.status_code, 200)

            # 6th request from IP A must be rate-limited (HTTP 429)
            resp_a = self.client.post(
                "/api/auth/login",
                headers={"X-Forwarded-For": "198.51.100.10, 10.0.0.1"},
            )
            self.assertEqual(resp_a.status_code, 429)
            self.assertIn("Rate limit exceeded", resp_a.json()["detail"])

            # Distinct IP B should still be allowed in its own bucket
            resp_b = self.client.post(
                "/api/auth/login",
                headers={"X-Forwarded-For": "198.51.100.20, 10.0.0.1"},
            )
            self.assertEqual(resp_b.status_code, 200)

    def test_content_security_policy_header_enforcement(self):
        """
        Audit Finding F-06:
        Verifies that Content-Security-Policy (CSP) is returned on responses,
        restricting scripts, styles, objects, and framing while permitting PDF.js worker.
        """
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)

        csp = resp.headers.get("content-security-policy")
        self.assertIsNotNone(csp, "Content-Security-Policy header is missing")
        self.assertIn("default-src 'self'", csp)
        self.assertIn("object-src 'none'", csp)
        self.assertIn("frame-ancestors 'none'", csp)
        self.assertIn("worker-src 'self' blob:", csp)
        self.assertIn("https://unpkg.com", csp)

    def test_production_csp_excludes_development_origins(self):
        """
        Production CSP Review:
        Verifies that production CSP excludes dev origins (http://localhost:8000, ws://localhost:5173)
        and enforces script-src 'self' without 'unsafe-inline'.
        """
        with patch.object(settings, "ENVIRONMENT", "production"):
            resp = self.client.get("/health")
            self.assertEqual(resp.status_code, 200)
            csp = resp.headers.get("content-security-policy")

            self.assertIn("connect-src 'self' https://unpkg.com;", csp)
            self.assertNotIn("http://localhost:8000", csp)
            self.assertNotIn("ws://localhost:5173", csp)
            self.assertIn("script-src 'self';", csp)
            self.assertIn("style-src 'self' 'unsafe-inline';", csp)
            self.assertIn("worker-src 'self' blob:;", csp)

    def test_development_csp_includes_dev_origins_for_vite_hmr(self):
        """
        Development CSP Review:
        Verifies that development CSP conditionally permits Vite HMR origins and inline dev scripts.
        """
        with patch.object(settings, "ENVIRONMENT", "development"):
            resp = self.client.get("/health")
            self.assertEqual(resp.status_code, 200)
            csp = resp.headers.get("content-security-policy")

            self.assertIn("http://localhost:8000", csp)
            self.assertIn("ws://localhost:5173", csp)
            self.assertIn("script-src 'self' 'unsafe-inline';", csp)

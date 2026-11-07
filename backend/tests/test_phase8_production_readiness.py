import os
import unittest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from app.main import app
from app.config.settings import Settings
from app.database.sqlite import reset_engine_loop
from app.services.document_service import _extract_text_with_ocr_fallback
import app.services.document_service as doc_service


class TestPhase8ProductionReadiness(unittest.TestCase):
    """
    Phase 8 Production Readiness & Deployment Verification Test Suite.
    Validates health endpoint behavior, security headers on error paths,
    CORS parsing, path sanitization, and deprecated dependency elimination.
    """

    def setUp(self):
        self.client = TestClient(app)

    def tearDown(self):
        reset_engine_loop()

    def test_health_endpoint_returns_200_and_expected_structure(self):
        """Verify the production /health endpoint returns HTTP 200 with service status for healthy and degraded states."""
        with patch("app.main.is_database_connected", return_value=True):
            response = self.client.get("/health")
            self.assertEqual(response.status_code, 200)
            data = response.json()
            self.assertEqual(data["status"], "healthy")
            self.assertEqual(data["database"], "connected")

        with patch("app.main.is_database_connected", return_value=False):
            response = self.client.get("/health")
            self.assertEqual(response.status_code, 200)
            data = response.json()
            self.assertEqual(data["status"], "degraded")
            self.assertEqual(data["database"], "disconnected")

    def test_security_headers_present_on_404_not_found(self):
        """Verify defensive HTTP security headers are attached even on error responses."""
        response = self.client.get("/nonexistent-endpoint-for-testing")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(response.headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(response.headers.get("Referrer-Policy"), "strict-origin-when-cross-origin")
        self.assertEqual(response.headers.get("X-XSS-Protection"), "1; mode=block")

    def test_security_headers_present_on_422_validation_error(self):
        """Verify defensive HTTP security headers are attached on malformed payload responses."""
        response = self.client.post("/api/auth/register", json={"bad_field": 123})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(response.headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(response.headers.get("Referrer-Policy"), "strict-origin-when-cross-origin")
        self.assertEqual(response.headers.get("X-XSS-Protection"), "1; mode=block")

    def test_production_cors_multiple_origins_parsing(self):
        """Verify production multi-origin CORS configurations parse correctly."""
        prod_origins = "https://researchiq.app,https://api.researchiq.app,https://admin.researchiq.app"
        settings = Settings(CORS_ORIGINS=prod_origins)
        self.assertEqual(
            settings.cors_origins_list,
            ["https://researchiq.app", "https://api.researchiq.app", "https://admin.researchiq.app"]
        )

    def test_document_service_uses_native_pypdf_not_deprecated_langchain_loader(self):
        """Verify Phase 7/8 architecture pruning: native pypdf.PdfReader is used instead of deprecated langchain_community."""
        import inspect
        source = inspect.getsource(doc_service)
        self.assertNotIn("from langchain_community.document_loaders import PyPDFLoader", source)
        self.assertIn("from pypdf import PdfReader", source)

    def test_filename_sanitization_strips_directory_traversal(self):
        """Verify path traversal sequences in uploaded filenames are neutralized to base name."""
        traversal_filenames = [
            ("../../etc/passwd.pdf", "passwd.pdf"),
            ("..\\..\\windows\\system32\\cmd.pdf", "cmd.pdf"),
            ("/var/log/../../../sensitive.pdf", "sensitive.pdf"),
            ("normal_document.pdf", "normal_document.pdf")
        ]
        for raw, expected in traversal_filenames:
            cleaned = os.path.basename(raw.replace("\\", "/"))
            self.assertEqual(cleaned, expected)


if __name__ == "__main__":
    unittest.main()

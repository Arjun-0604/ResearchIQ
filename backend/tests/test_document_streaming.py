import os
import io
import re
import tempfile
import unittest
from uuid import uuid4
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.config.settings import settings
from app.services.document_service import parse_byte_range, stream_document_file
from app.utils.dependencies import get_current_user
from app.database.sqlite import init_db, close_db, session_scope
from app.database.models import User, Document


class TestDocumentStreamingUnit(unittest.TestCase):
    """Unit tests for byte range parsing and helper functions."""

    def test_parse_byte_range_full_and_closed_ranges(self):
        total = 1000
        # No header or empty
        self.assertEqual(parse_byte_range(None, total), (False, True, 0, 999))
        self.assertEqual(parse_byte_range("", total), (False, True, 0, 999))

        # Valid closed range
        self.assertEqual(parse_byte_range("bytes=0-499", total), (True, True, 0, 499))
        self.assertEqual(parse_byte_range("bytes=100-200", total), (True, True, 100, 200))
        self.assertEqual(parse_byte_range("bytes=0-0", total), (True, True, 0, 0))

        # End clamped to file boundary
        self.assertEqual(parse_byte_range("bytes=0-5000", total), (True, True, 0, 999))

    def test_parse_byte_range_open_ended_and_suffix(self):
        total = 1000
        # Open-ended: bytes=start-
        self.assertEqual(parse_byte_range("bytes=500-", total), (True, True, 500, 999))
        self.assertEqual(parse_byte_range("bytes=0-", total), (True, True, 0, 999))

        # Suffix range: bytes=-suffix
        self.assertEqual(parse_byte_range("bytes=-200", total), (True, True, 800, 999))
        self.assertEqual(parse_byte_range("bytes=-1000", total), (True, True, 0, 999))
        # Suffix greater than file size clamps to entire file
        self.assertEqual(parse_byte_range("bytes=-5000", total), (True, True, 0, 999))

    def test_parse_byte_range_unsatisfiable(self):
        total = 1000
        # Start beyond file boundary
        self.assertEqual(parse_byte_range("bytes=1000-", total), (True, False, 0, 0))
        self.assertEqual(parse_byte_range("bytes=1500-2000", total), (True, False, 0, 0))

        # Inverted range: start > end
        self.assertEqual(parse_byte_range("bytes=500-400", total), (True, False, 0, 0))

        # Invalid suffix <= 0
        self.assertEqual(parse_byte_range("bytes=-0", total), (True, False, 0, 0))

        # Empty file total_size == 0
        self.assertEqual(parse_byte_range("bytes=0-10", 0), (True, False, 0, 0))

    def test_parse_byte_range_malformed_ignored(self):
        total = 1000
        # Unsupported units (must be ignored per RFC 7233)
        self.assertEqual(parse_byte_range("pages=1-2", total), (False, True, 0, 999))
        self.assertEqual(parse_byte_range("items=0-10", total), (False, True, 0, 999))
        self.assertEqual(parse_byte_range("malformed_header", total), (False, True, 0, 999))

        # Syntax errors
        self.assertEqual(parse_byte_range("bytes=-", total), (False, True, 0, 999))
        self.assertEqual(parse_byte_range("bytes=abc-def", total), (False, True, 0, 999))
        self.assertEqual(parse_byte_range("bytes=1-2-3", total), (False, True, 0, 999))

        # Multipart comma ranges ignored safely
        self.assertEqual(parse_byte_range("bytes=0-100,200-300", total), (False, True, 0, 999))


class TestDocumentStreamingIntegration(unittest.IsolatedAsyncioTestCase):
    """Integration test suite for GET /api/documents/{id}/file streaming endpoint."""

    async def asyncSetUp(self):
        await init_db(custom_url="sqlite+aiosqlite:///:memory:", force_reconnect=True)
        self.temp_dir = tempfile.TemporaryDirectory()
        self.prev_upload_dir = settings.UPLOAD_DIRECTORY
        settings.UPLOAD_DIRECTORY = self.temp_dir.name

        self.user_a_id = uuid4().hex
        self.user_b_id = uuid4().hex
        self.user_a = {"id": self.user_a_id, "_id": self.user_a_id, "email": "usera@example.com"}
        self.user_b = {"id": self.user_b_id, "_id": self.user_b_id, "email": "userb@example.com"}

        # Create dummy PDF file (1024 bytes)
        self.pdf_filename = "test_document_1024.pdf"
        self.pdf_bytes = b"%PDF-1.4\n" + b"X" * 1000 + b"\n%%EOF"
        self.total_size = len(self.pdf_bytes)
        self.file_path = os.path.join(self.temp_dir.name, self.pdf_filename)
        with open(self.file_path, "wb") as f:
            f.write(self.pdf_bytes)

        self.doc_id = uuid4().hex
        async with session_scope() as session:
            user_a = User(id=self.user_a_id, name="User A", email="usera@example.com", password_hash="hash")
            user_b = User(id=self.user_b_id, name="User B", email="userb@example.com", password_hash="hash")
            doc = Document(
                id=self.doc_id,
                user_id=self.user_a_id,
                filename=self.pdf_filename,
                original_filename="Sample_Research.pdf",
                file_size=self.total_size,
                status="ready"
            )
            session.add(user_a)
            session.add(user_b)
            session.add(doc)

    async def asyncTearDown(self):
        app.dependency_overrides.clear()
        settings.UPLOAD_DIRECTORY = self.prev_upload_dir
        self.temp_dir.cleanup()
        await close_db()

    async def test_stream_authenticated_full_pdf_200(self):
        app.dependency_overrides[get_current_user] = lambda: self.user_a

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
            res = await client.get(f"/api/documents/{self.doc_id}/file")
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.headers.get("content-type"), "application/pdf")
            self.assertIn("inline", res.headers.get("content-disposition", ""))
            self.assertIn("Sample_Research.pdf", res.headers.get("content-disposition", ""))
            self.assertEqual(res.headers.get("accept-ranges"), "bytes")
            self.assertEqual(res.headers.get("content-length"), str(self.total_size))
            self.assertEqual(res.content, self.pdf_bytes)

    async def test_stream_valid_byte_range_206(self):
        app.dependency_overrides[get_current_user] = lambda: self.user_a

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
            headers = {"Range": "bytes=0-499"}
            res = await client.get(f"/api/documents/{self.doc_id}/file", headers=headers)
            self.assertEqual(res.status_code, 206)
            self.assertEqual(res.headers.get("content-type"), "application/pdf")
            self.assertEqual(res.headers.get("content-range"), f"bytes 0-499/{self.total_size}")
            self.assertEqual(res.headers.get("content-length"), "500")
            self.assertEqual(res.headers.get("accept-ranges"), "bytes")
            self.assertEqual(res.content, self.pdf_bytes[0:500])

    async def test_stream_open_ended_byte_range_206(self):
        app.dependency_overrides[get_current_user] = lambda: self.user_a

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
            headers = {"Range": "bytes=500-"}
            res = await client.get(f"/api/documents/{self.doc_id}/file", headers=headers)
            self.assertEqual(res.status_code, 206)
            expected_len = self.total_size - 500
            self.assertEqual(res.headers.get("content-range"), f"bytes 500-{self.total_size - 1}/{self.total_size}")
            self.assertEqual(res.headers.get("content-length"), str(expected_len))
            self.assertEqual(res.content, self.pdf_bytes[500:])

    async def test_stream_suffix_byte_range_206(self):
        app.dependency_overrides[get_current_user] = lambda: self.user_a

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
            headers = {"Range": "bytes=-200"}
            res = await client.get(f"/api/documents/{self.doc_id}/file", headers=headers)
            self.assertEqual(res.status_code, 206)
            start_expected = self.total_size - 200
            self.assertEqual(res.headers.get("content-range"), f"bytes {start_expected}-{self.total_size - 1}/{self.total_size}")
            self.assertEqual(res.headers.get("content-length"), "200")
            self.assertEqual(res.content, self.pdf_bytes[-200:])

    async def test_stream_unsatisfiable_range_416(self):
        app.dependency_overrides[get_current_user] = lambda: self.user_a

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
            # Range beyond file boundary
            headers = {"Range": f"bytes={self.total_size + 100}-{self.total_size + 200}"}
            res = await client.get(f"/api/documents/{self.doc_id}/file", headers=headers)
            self.assertEqual(res.status_code, 416)
            self.assertEqual(res.headers.get("content-range"), f"bytes */{self.total_size}")
            self.assertEqual(res.headers.get("accept-ranges"), "bytes")

            # Inverted range start > end
            headers_inv = {"Range": "bytes=600-400"}
            res_inv = await client.get(f"/api/documents/{self.doc_id}/file", headers=headers_inv)
            self.assertEqual(res_inv.status_code, 416)
            self.assertEqual(res_inv.headers.get("content-range"), f"bytes */{self.total_size}")

    async def test_stream_malformed_range_falls_back_to_full_200(self):
        app.dependency_overrides[get_current_user] = lambda: self.user_a

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
            headers = {"Range": "bytes=invalid-syntax"}
            res = await client.get(f"/api/documents/{self.doc_id}/file", headers=headers)
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.headers.get("content-length"), str(self.total_size))
            self.assertEqual(res.content, self.pdf_bytes)

    async def test_stream_missing_document_404(self):
        app.dependency_overrides[get_current_user] = lambda: self.user_a

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
            non_existent_id = uuid4().hex
            res = await client.get(f"/api/documents/{non_existent_id}/file")
            self.assertEqual(res.status_code, 404)
            self.assertEqual(res.json().get("detail"), "Document not found")

    async def test_stream_invalid_document_id_400(self):
        app.dependency_overrides[get_current_user] = lambda: self.user_a

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
            res = await client.get("/api/documents/invalid-format-id/file")
            self.assertEqual(res.status_code, 400)
            self.assertIn("Invalid document ID format", res.json().get("detail", ""))

    async def test_stream_cross_user_access_forbidden_403(self):
        # User B attempts to access User A's document
        app.dependency_overrides[get_current_user] = lambda: self.user_b

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
            res = await client.get(f"/api/documents/{self.doc_id}/file")
            self.assertEqual(res.status_code, 403)
            self.assertEqual(res.json().get("detail"), "Forbidden")

    async def test_stream_unauthenticated_access_401(self):
        # No dependency override; real auth dependency requires Bearer token
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
            res = await client.get(f"/api/documents/{self.doc_id}/file")
            self.assertEqual(res.status_code, 401)

    async def test_stream_missing_file_on_disk_404(self):
        missing_doc_id = uuid4().hex
        async with session_scope() as session:
            doc = Document(
                id=missing_doc_id,
                user_id=self.user_a_id,
                filename="non_existent_file_on_disk.pdf",
                original_filename="Missing.pdf",
                file_size=100,
                status="ready"
            )
            session.add(doc)

        app.dependency_overrides[get_current_user] = lambda: self.user_a

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
            res = await client.get(f"/api/documents/{missing_doc_id}/file")
            self.assertEqual(res.status_code, 404)
            self.assertIn("Document file not found", res.json().get("detail", ""))

    async def test_stream_path_traversal_prevention_404(self):
        traversal_doc_id = uuid4().hex
        async with session_scope() as session:
            doc = Document(
                id=traversal_doc_id,
                user_id=self.user_a_id,
                filename="../../etc/passwd",
                original_filename="Passwd.pdf",
                file_size=100,
                status="ready"
            )
            session.add(doc)

        app.dependency_overrides[get_current_user] = lambda: self.user_a

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
            res = await client.get(f"/api/documents/{traversal_doc_id}/file")
            self.assertEqual(res.status_code, 404)


if __name__ == "__main__":
    unittest.main()


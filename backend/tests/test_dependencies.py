import unittest
from unittest.mock import patch, MagicMock
import os
import sys
from uuid import uuid4

backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from fastapi import HTTPException
from app.utils import dependencies
from app.database.sqlite import init_db, close_db, session_scope
from app.database.models import User


class TestDependenciesAuth(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await init_db(custom_url="sqlite+aiosqlite:///:memory:", force_reconnect=True)

    async def asyncTearDown(self):
        await close_db()

    async def test_missing_credentials_raises_401(self):
        with self.assertRaises(HTTPException) as ctx:
            await dependencies.get_current_user(None)
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertEqual(ctx.exception.detail, "Authentication required")

    async def test_invalid_scheme_raises_401(self):
        mock_creds = MagicMock()
        mock_creds.scheme = "Basic"
        mock_creds.credentials = "dXNlcjpwYXNz"

        with self.assertRaises(HTTPException) as ctx:
            await dependencies.get_current_user(mock_creds)
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertEqual(ctx.exception.detail, "Invalid authentication scheme")

    @patch("app.utils.dependencies.decode_token")
    async def test_malformed_user_id_in_token_raises_401(self, mock_decode):
        mock_decode.return_value = {"sub": "not-a-valid-hex-or-uuid!@#"}
        mock_creds = MagicMock()
        mock_creds.scheme = "Bearer"
        mock_creds.credentials = "fake.jwt.token"

        with self.assertRaises(HTTPException) as ctx:
            await dependencies.get_current_user(mock_creds)
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertEqual(ctx.exception.detail, "Invalid token payload")

    @patch("app.utils.dependencies.decode_token")
    async def test_user_not_found_raises_401(self, mock_decode):
        valid_id = uuid4().hex
        mock_decode.return_value = {"sub": valid_id}
        mock_creds = MagicMock()
        mock_creds.scheme = "Bearer"
        mock_creds.credentials = "fake.jwt.token"

        with self.assertRaises(HTTPException) as ctx:
            await dependencies.get_current_user(mock_creds)
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertEqual(ctx.exception.detail, "User not found")

    @patch("app.utils.dependencies.decode_token")
    async def test_valid_token_returns_sanitized_user(self, mock_decode):
        valid_id = uuid4().hex
        mock_decode.return_value = {"sub": valid_id}
        mock_creds = MagicMock()
        mock_creds.scheme = "Bearer"
        mock_creds.credentials = "fake.jwt.token"

        async with session_scope() as session:
            db_user = User(
                id=valid_id,
                name="DocuMind Researcher",
                email="documind@example.com",
                password_hash="$2b$12$hashedpwd"
            )
            session.add(db_user)

        user = await dependencies.get_current_user(mock_creds)
        self.assertEqual(user["email"], "documind@example.com")
        self.assertNotIn("password_hash", user)


if __name__ == "__main__":
    unittest.main()

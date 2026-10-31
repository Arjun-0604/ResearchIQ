import unittest
from unittest.mock import patch, MagicMock, AsyncMock
import os
import sys

backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from tests.mock_env import setup_mock_modules, MockHTTPException, MockObjectId, run_coro
setup_mock_modules()

from app.utils import dependencies


class TestDependenciesAuth(unittest.TestCase):
    def test_missing_credentials_raises_401(self):
        with self.assertRaises(MockHTTPException) as ctx:
            run_coro(dependencies.get_current_user(None))
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertEqual(ctx.exception.detail, "Authentication required")

    def test_invalid_scheme_raises_401(self):
        mock_creds = MagicMock()
        mock_creds.scheme = "Basic"
        mock_creds.credentials = "dXNlcjpwYXNz"

        with self.assertRaises(MockHTTPException) as ctx:
            run_coro(dependencies.get_current_user(mock_creds))
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertEqual(ctx.exception.detail, "Invalid authentication scheme")

    @patch("app.utils.dependencies.decode_token")
    def test_malformed_user_id_in_token_raises_401(self, mock_decode):
        mock_decode.return_value = {"sub": "not-a-valid-hex-objectid"}
        mock_creds = MagicMock()
        mock_creds.scheme = "Bearer"
        mock_creds.credentials = "fake.jwt.token"

        with self.assertRaises(MockHTTPException) as ctx:
            run_coro(dependencies.get_current_user(mock_creds))
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertEqual(ctx.exception.detail, "Invalid token payload")

    @patch("app.utils.dependencies.decode_token")
    @patch("app.utils.dependencies.get_database")
    def test_user_not_found_raises_401(self, mock_get_db, mock_decode):
        valid_oid_str = "507f1f77bcf86cd799439011"
        mock_decode.return_value = {"sub": valid_oid_str}
        mock_creds = MagicMock()
        mock_creds.scheme = "Bearer"
        mock_creds.credentials = "fake.jwt.token"

        mock_db = MagicMock()
        mock_db.users.find_one = AsyncMock(return_value=None)
        mock_get_db.return_value = mock_db

        with self.assertRaises(MockHTTPException) as ctx:
            run_coro(dependencies.get_current_user(mock_creds))
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertEqual(ctx.exception.detail, "User not found")

    @patch("app.utils.dependencies.decode_token")
    @patch("app.utils.dependencies.get_database")
    def test_valid_token_returns_sanitized_user(self, mock_get_db, mock_decode):
        valid_oid_str = "507f1f77bcf86cd799439011"
        valid_oid = MockObjectId(valid_oid_str)
        mock_decode.return_value = {"sub": valid_oid_str}
        mock_creds = MagicMock()
        mock_creds.scheme = "Bearer"
        mock_creds.credentials = "fake.jwt.token"

        user_in_db = {
            "_id": valid_oid,
            "name": "DocuMind Researcher",
            "email": "documind@example.com",
            "password_hash": "$2b$12$hashedpwd"
        }
        mock_db = MagicMock()
        mock_db.users.find_one = AsyncMock(return_value=user_in_db)
        mock_get_db.return_value = mock_db

        user = run_coro(dependencies.get_current_user(mock_creds))
        self.assertEqual(user["email"], "documind@example.com")
        self.assertNotIn("password_hash", user)


if __name__ == "__main__":
    unittest.main()

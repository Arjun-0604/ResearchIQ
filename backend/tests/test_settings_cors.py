import unittest
import os
import sys

backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from tests.mock_env import setup_mock_modules
setup_mock_modules()

from app.config.settings import Settings


class TestSettingsCORS(unittest.TestCase):
    def test_default_cors_origins_list(self):
        s = Settings()
        origins = s.cors_origins_list
        self.assertIsInstance(origins, list)
        self.assertIn("http://localhost:5173", origins)
        self.assertIn("http://localhost:3000", origins)

    def test_custom_comma_separated_cors_string(self):
        s = Settings(CORS_ORIGINS="https://documind.ai, https://app.documind.ai , http://localhost:8080")
        origins = s.cors_origins_list
        self.assertEqual(origins, [
            "https://documind.ai",
            "https://app.documind.ai",
            "http://localhost:8080"
        ])

    def test_cors_origins_as_list(self):
        expected = ["https://myenterprise.com"]
        s = Settings(CORS_ORIGINS=expected)
        origins = s.cors_origins_list
        self.assertEqual(origins, expected)


if __name__ == "__main__":
    unittest.main()

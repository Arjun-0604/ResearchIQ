import unittest
from unittest.mock import patch, AsyncMock
import os
import sys

backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from tests.mock_env import setup_mock_modules, run_coro
setup_mock_modules()

from app import main


class TestMainLifespan(unittest.TestCase):
    @patch("app.main.close_db", new_callable=AsyncMock)
    @patch("app.main.connect_db", new_callable=AsyncMock)
    def test_lifespan_startup_and_shutdown(self, mock_connect, mock_close):
        async def run_lifespan():
            async with main.lifespan(main.app):
                mock_connect.assert_called_once()
                mock_close.assert_not_called()
            mock_close.assert_called_once()

        run_coro(run_lifespan())

    def test_app_title_and_routes(self):
        self.assertIn("DocuMind AI", main.app.title)


if __name__ == "__main__":
    unittest.main()

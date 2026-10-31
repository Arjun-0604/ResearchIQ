import unittest
import os
import sys

# Ensure backend directory is in sys.path
backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from tests.mock_env import setup_mock_modules, MockObjectId, MockHTTPException
setup_mock_modules()

from app.utils.validation import validate_object_id
from bson import ObjectId


class TestObjectIdValidation(unittest.TestCase):
    def test_valid_hex_string_conversion(self):
        valid_hex = "507f1f77bcf86cd799439011"
        res = validate_object_id(valid_hex, "test ID")
        self.assertEqual(str(res), valid_hex)

    def test_already_object_id_instance(self):
        oid = ObjectId("507f1f77bcf86cd799439011")
        res = validate_object_id(oid, "test ID")
        self.assertEqual(res, oid)

    def test_invalid_length_string_raises_http_exception(self):
        short_id = "12345"
        with self.assertRaises(MockHTTPException) as ctx:
            validate_object_id(short_id, "document ID")
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertIn("Invalid document ID format", ctx.exception.detail)

    def test_invalid_characters_raises_http_exception(self):
        non_hex_id = "507f1f77bcf86cd7994390zz"
        with self.assertRaises(MockHTTPException) as ctx:
            validate_object_id(non_hex_id, "document ID")
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertIn("Invalid document ID format", ctx.exception.detail)

    def test_none_value_raises_http_exception(self):
        with self.assertRaises(MockHTTPException) as ctx:
            validate_object_id(None, "user ID")
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertIn("user ID is required", ctx.exception.detail)

    def test_custom_status_code_and_detail(self):
        invalid_id = "bad-id"
        with self.assertRaises(MockHTTPException) as ctx:
            validate_object_id(
                invalid_id,
                "document ID",
                status_code=404,
                error_detail="Document not found"
            )
        self.assertEqual(ctx.exception.status_code, 404)
        self.assertEqual(ctx.exception.detail, "Document not found")


if __name__ == "__main__":
    unittest.main()

import os
import pytest
from pydantic import ValidationError
from app.config.settings import Settings


def test_valid_random_secret_at_least_32_chars_accepted():
    """Verify that a 32-character random string is accepted."""
    sec = "a" * 32
    s = Settings(JWT_SECRET=sec, _env_file=None)
    assert s.JWT_SECRET == sec


def test_valid_64_character_hex_secret_accepted():
    """Verify that a 64-character hex secret is accepted."""
    sec = "4f7a1b8c9d0e2f3a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a"
    s = Settings(JWT_SECRET=sec, _env_file=None)
    assert s.JWT_SECRET == sec


def test_legitimate_secret_containing_placeholder_substring_accepted():
    """Verify that legitimate secrets with substrings like 'secret' or 'hex' are not falsely rejected."""
    sec = "my_custom_production_key_with_secret_and_hex_characters_123456"
    s = Settings(JWT_SECRET=sec, _env_file=None)
    assert s.JWT_SECRET == sec


def test_missing_or_none_jwt_secret_rejected():
    """Verify that missing/None JWT_SECRET is rejected."""
    with pytest.raises((ValidationError, ValueError)):
        Settings(JWT_SECRET=None, _env_file=None)


def test_empty_jwt_secret_rejected():
    """Verify that an empty string is rejected."""
    with pytest.raises((ValidationError, ValueError)):
        Settings(JWT_SECRET="", _env_file=None)


def test_whitespace_only_jwt_secret_rejected():
    """Verify that whitespace-only strings are rejected."""
    with pytest.raises((ValidationError, ValueError)):
        Settings(JWT_SECRET="   \t  \n  ", _env_file=None)


def test_short_jwt_secret_rejected():
    """Verify that strings shorter than 32 characters are rejected."""
    with pytest.raises((ValidationError, ValueError)):
        Settings(JWT_SECRET="short_key_under_32_chars_123", _env_file=None)


def test_31_char_boundary_rejected():
    """Verify that a 31-character non-placeholder secret is strictly rejected at the boundary."""
    sec = "a" * 31
    with pytest.raises((ValidationError, ValueError)):
        Settings(JWT_SECRET=sec, _env_file=None)


def test_readme_placeholder_rejected():
    """Verify that the README placeholder 'your_generated_secure_jwt_secret_hex_key' is rejected."""
    with pytest.raises((ValidationError, ValueError)):
        Settings(JWT_SECRET="your_generated_secure_jwt_secret_hex_key", _env_file=None)
    with pytest.raises((ValidationError, ValueError)):
        Settings(JWT_SECRET="YOUR_GENERATED_SECURE_JWT_SECRET_HEX_KEY", _env_file=None)


@pytest.mark.parametrize("placeholder", [
    "change_this_secret",
    "CHANGE_THIS_SECRET",
    "Change_This_Secret",
    "your_32_byte_random_hex_jwt_secret_key_here",
    "YOUR_32_BYTE_RANDOM_HEX_JWT_SECRET_KEY_HERE",
    "your_64_character_hex_secret_key_here",
    "Your_64_Character_Hex_Secret_Key_Here",
    "your_generated_secure_jwt_secret_hex_key",
    "YOUR_GENERATED_SECURE_JWT_SECRET_HEX_KEY",
    "Your_Generated_Secure_Jwt_Secret_Hex_Key",
    "your-secret-key",
    "your_secret_key",
    "your-jwt-secret",
    "your_jwt_secret",
    "changeme",
    "CHANGEME",
    "secret",
])
def test_known_and_long_placeholders_rejected(placeholder):
    """Verify that known defaults and documentation placeholders are rejected regardless of length."""
    with pytest.raises((ValidationError, ValueError)):
        Settings(JWT_SECRET=placeholder, _env_file=None)


@pytest.mark.parametrize("env_val", ["production", "development", "dev", "testing", "local", "staging", ""])
def test_jwt_validation_enforced_across_all_environments(env_val):
    """Verify that JWT secret validation is strictly enforced regardless of the ENVIRONMENT setting."""
    # 1. Insecure default must fail in this environment
    with pytest.raises((ValidationError, ValueError)):
        Settings(JWT_SECRET="change_this_secret", ENVIRONMENT=env_val, _env_file=None)

    # 2. Short secret must fail in this environment
    with pytest.raises((ValidationError, ValueError)):
        Settings(JWT_SECRET="short_key", ENVIRONMENT=env_val, _env_file=None)

    # 3. Valid secret must succeed in this environment
    valid_sec = "6f8e2d4c0b1a9f7e5d3c1b0a8f6e4d2c0b1a9f7e5d3c1b0a8f6e4d2c0b1a9f7e"
    s = Settings(JWT_SECRET=valid_sec, ENVIRONMENT=env_val, _env_file=None)
    assert s.JWT_SECRET == valid_sec

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, field_validator

ALLOWED_MODELS = (
    "openrouter/free",
    "openai/gpt-4o-mini",
    "anthropic/claude-3.5-haiku",
    "meta-llama/llama-3.3-70b-instruct",
)

class RegisterRequest(BaseModel):
    name: str
    email: EmailStr
    password: str = Field(..., min_length=8)

    @field_validator("password")
    @classmethod
    def validate_password_byte_length(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Password must not exceed 72 bytes in UTF-8 representation (bcrypt limit)")
        return v

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8)

    @field_validator("new_password")
    @classmethod
    def validate_new_password_byte_length(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Password must not exceed 72 bytes in UTF-8 representation (bcrypt limit)")
        return v

class UpdateProfileRequest(BaseModel):
    name: str | None = None

class UserSettingsResponse(BaseModel):
    user_id: Optional[str] = None
    default_model: str
    default_temperature: float
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

class UserSettingsUpdateRequest(BaseModel):
    default_model: Optional[str] = Field(None, description="Selected LLM model identifier")
    default_temperature: Optional[float] = Field(None, ge=0.0, le=1.0, description="Temperature between 0.0 and 1.0")

    @field_validator("default_model")
    @classmethod
    def validate_allowed_model(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        clean = v.strip() if isinstance(v, str) else ""
        if clean not in ALLOWED_MODELS:
            raise ValueError(
                f"Invalid model '{v}'. Supported models are: {', '.join(ALLOWED_MODELS)}"
            )
        return clean

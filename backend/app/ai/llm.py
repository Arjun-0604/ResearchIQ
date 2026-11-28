import logging
from typing import Optional
from langchain_openai import ChatOpenAI
from app.config.settings import settings

logger = logging.getLogger(__name__)


class LLMError(Exception):
    """Base exception for LLM operations."""
    def __init__(self, message: str, status_code: int = 502, error_code: str = "llm_error"):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code


class LLMAuthenticationError(LLMError):
    def __init__(self, message: str = "LLM provider authentication failed. Please check your API key."):
        # Use 502 Bad Gateway to prevent client-side JWT auth interceptors from logging out the application user
        super().__init__(message, status_code=502, error_code="provider_auth_failed")


class LLMRateLimitError(LLMError):
    def __init__(self, message: str = "LLM provider rate limit or quota exceeded. Please retry later."):
        super().__init__(message, status_code=429, error_code="rate_limit_exceeded")


class LLMModelNotFoundError(LLMError):
    def __init__(self, message: str = "Configured LLM model is not found or unavailable on OpenRouter."):
        super().__init__(message, status_code=404, error_code="model_not_found")


class LLMConnectionError(LLMError):
    def __init__(self, message: str = "Failed to connect to LLM provider. Please check network connectivity."):
        super().__init__(message, status_code=502, error_code="connection_failed")


class LLMTimeoutError(LLMError):
    def __init__(self, message: str = "LLM request timed out."):
        super().__init__(message, status_code=504, error_code="timeout")


def handle_llm_exception(exc: Exception, action_name: str = "operation", model: Optional[str] = None) -> LLMError:
    """
    Safely inspects and maps upstream LLM exceptions to user-friendly LLMErrors.
    Never leaks API keys or internal trace secrets.
    """
    exc_str = str(exc)
    exc_name = exc.__class__.__name__
    target_model = model or settings.LLM_MODEL

    logger.warning("LLM exception during %s (%s): %s", action_name, exc_name, exc_str[:200])

    # 401 Unauthorized from Provider (Invalid / Missing / Revoked Key)
    if "AuthenticationError" in exc_name or "401" in exc_str or "Missing Authentication header" in exc_str or "User not found" in exc_str:
        return LLMAuthenticationError(
            "OpenRouter authentication failed: Invalid or missing API key. Please check LLM_API_KEY in your backend .env file."
        )

    # 429 Rate Limit / Out of Credits
    if "RateLimitError" in exc_name or "429" in exc_str or "credits" in exc_str.lower() or "quota" in exc_str.lower():
        return LLMRateLimitError(
            "OpenRouter rate limit or credit quota exceeded. Please check your OpenRouter account balance."
        )

    # 404 Model Not Found
    if "NotFoundError" in exc_name or "404" in exc_str or ("model" in exc_str.lower() and "not found" in exc_str.lower()):
        return LLMModelNotFoundError(
            f"Configured LLM model '{target_model}' was not found or is unavailable on OpenRouter."
        )

    # Timeout
    if "Timeout" in exc_name or "timed out" in exc_str.lower():
        return LLMTimeoutError(
            f"LLM request timed out during {action_name}. Provider might be experiencing latency."
        )

    # Connection / Network error
    if "APIConnectionError" in exc_name or "ConnectError" in exc_name or "ConnectTimeout" in exc_name:
        return LLMConnectionError(
            "Failed to reach LLM provider (OpenRouter). Please verify network access."
        )

    # Generic fallback
    return LLMError(
        f"LLM {action_name} failed: {exc_str[:150] or 'Unexpected response from provider'}",
        status_code=502,
        error_code="generic_provider_error"
    )


def get_llm(
    model: Optional[str] = None,
    temperature: Optional[float] = None,
    streaming: bool = False,
    timeout: float = 60.0,
    max_retries: int = 2,
) -> ChatOpenAI:
    """
    Instantiates and returns a ChatOpenAI client pointing to OpenRouter.
    """
    resolved_model = model or settings.LLM_MODEL
    resolved_temperature = 0.3 if temperature is None else float(temperature)

    return ChatOpenAI(
        api_key=settings.LLM_API_KEY,
        base_url=settings.LLM_BASE_URL,
        model=resolved_model,
        temperature=resolved_temperature,
        streaming=streaming,
        timeout=timeout,
        max_retries=max_retries,
        default_headers={
            "HTTP-Referer": "http://localhost:5173",
            "X-Title": "Enterprise AI Document Research Assistant",
        },
    )

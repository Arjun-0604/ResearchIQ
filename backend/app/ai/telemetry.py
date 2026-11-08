import math
from datetime import datetime, timezone
from typing import Optional, Any
from pydantic import BaseModel, Field

# Pricing reference per 1,000,000 tokens (USD)
# Tuple format: (Prompt/Input USD per 1M, Completion/Output USD per 1M)
MODEL_PRICING_PER_1M: dict[str, tuple[float, float]] = {
    "openai/gpt-4o-mini": (0.15, 0.60),
    "openai/gpt-4o": (2.50, 10.00),
    "anthropic/claude-3-haiku": (0.25, 1.25),
    "anthropic/claude-3.5-sonnet": (3.00, 15.00),
    "meta-llama/llama-3.1-8b-instruct": (0.055, 0.055),
    "meta-llama/llama-3.3-70b-instruct": (0.12, 0.30),
    "deepseek/deepseek-chat": (0.14, 0.28),
    "google/gemini-flash-1.5": (0.075, 0.30),
    "default": (0.20, 0.80),
}


class TokenTelemetry(BaseModel):
    """
    Standardized token and cost telemetry record for LLM generations.
    Distinguishes provider-reported usage from offline heuristics.
    Never persists raw API keys or confidential prompt payloads.
    """
    provider: str = Field(default="openrouter", description="LLM provider name")
    model: str = Field(..., description="Upstream model identifier")
    prompt_tokens: int = Field(default=0, ge=0)
    completion_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)
    estimated_cost_usd: float = Field(default=0.0, ge=0.0)
    usage_source: str = Field(default="provider_reported", description="'provider_reported' or 'estimated'")
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "model": self.model,
            "prompt_tokens": int(self.prompt_tokens),
            "completion_tokens": int(self.completion_tokens),
            "total_tokens": int(self.total_tokens),
            "estimated_cost_usd": round(float(self.estimated_cost_usd), 6),
            "usage_source": self.usage_source,
            "timestamp": self.timestamp,
        }


def calculate_cost_usd(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    """
    Calculates estimated USD cost from token counts and model pricing tables.
    """
    model_key = model.lower() if model else "default"
    # Match prefix or exact model name
    rates = MODEL_PRICING_PER_1M.get(model_key)
    if rates is None:
        for k, v in MODEL_PRICING_PER_1M.items():
            if k in model_key or model_key in k:
                rates = v
                break
    if rates is None:
        rates = MODEL_PRICING_PER_1M["default"]

    prompt_rate, completion_rate = rates
    cost = (prompt_tokens * prompt_rate + completion_tokens * completion_rate) / 1_000_000.0
    return round(max(0.0, cost), 6)


def estimate_tokens_from_text(text: str) -> int:
    """
    Fallback token counter using standard heuristic (~4 characters per token).
    Used exclusively when an upstream provider omits usage metadata.
    """
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 4))


def extract_telemetry_from_response(
    response: Any,
    model: str,
    provider: str = "openrouter",
    prompt_text: str = "",
    completion_text: str = "",
) -> TokenTelemetry:
    """
    Extracts usage information from LangChain/OpenAI AIMessage objects.
    Falls back to deterministic character-length estimation if provider usage is missing.
    """
    prompt_tokens = 0
    completion_tokens = 0
    total_tokens = 0
    usage_source = "estimated"

    # Attempt 1: Standard LangChain usage_metadata attribute
    usage_metadata = getattr(response, "usage_metadata", None)
    if isinstance(usage_metadata, dict) and usage_metadata:
        prompt_tokens = usage_metadata.get("input_tokens", 0)
        completion_tokens = usage_metadata.get("output_tokens", 0)
        total_tokens = usage_metadata.get("total_tokens", prompt_tokens + completion_tokens)
        if total_tokens > 0:
            usage_source = "provider_reported"

    # Attempt 2: response_metadata['token_usage'] or ['usage']
    if usage_source != "provider_reported":
        resp_meta = getattr(response, "response_metadata", {})
        if isinstance(resp_meta, dict):
            token_usage = resp_meta.get("token_usage") or resp_meta.get("usage")
            if isinstance(token_usage, dict) and token_usage:
                prompt_tokens = token_usage.get("prompt_tokens", 0)
                completion_tokens = token_usage.get("completion_tokens", 0)
                total_tokens = token_usage.get("total_tokens", prompt_tokens + completion_tokens)
                if total_tokens > 0:
                    usage_source = "provider_reported"

    # Attempt 3: Heuristic estimation fallback
    if usage_source != "provider_reported":
        content = getattr(response, "content", "") if response is not None else completion_text
        completion_tokens = estimate_tokens_from_text(str(content) or completion_text)
        prompt_tokens = estimate_tokens_from_text(prompt_text)
        total_tokens = prompt_tokens + completion_tokens
        usage_source = "estimated"

    cost = calculate_cost_usd(model, prompt_tokens, completion_tokens)

    return TokenTelemetry(
        provider=provider,
        model=model,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
        estimated_cost_usd=cost,
        usage_source=usage_source,
    )

"""Runtime settings, read from environment variables.

Everything is optional: with no LLM key configured the assistant falls back to
the built-in rule-based engine, so the app works out of the box.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


@dataclass(frozen=True)
class Settings:
    # LLM provider: "auto" (pick from whichever key is set), "freellmapi",
    # "openai" (any OpenAI-compatible API), "anthropic" or "none".
    llm_provider: str = "auto"
    # Key, base URL and model for an OpenAI-compatible provider such as FreeLLMAPI.
    # Empty base URL / model mean "use the provider's default".
    llm_api_key: str = ""
    llm_base_url: str = ""
    llm_model: str = ""
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-5-5"
    llm_timeout_seconds: float = 45.0
    llm_max_tokens: int = 1024

    default_currency: str = "INR"
    max_upload_bytes: int = 4 * 1024 * 1024  # Vercel caps request bodies at 4.5 MB
    max_transactions: int = 5000
    allowed_origins: list[str] = field(default_factory=list)
    on_vercel: bool = False

    @classmethod
    def from_env(cls) -> "Settings":
        origins = [o.strip() for o in _env("ALLOWED_ORIGINS").split(",") if o.strip()]
        return cls(
            llm_provider=_env("LLM_PROVIDER", "auto").lower() or "auto",
            # OPENAI_* names are still accepted for older configs.
            llm_api_key=_env("LLM_API_KEY") or _env("OPENAI_API_KEY"),
            llm_base_url=(_env("LLM_BASE_URL") or _env("OPENAI_BASE_URL")).rstrip("/"),
            llm_model=_env("LLM_MODEL") or _env("OPENAI_MODEL"),
            anthropic_api_key=_env("ANTHROPIC_API_KEY"),
            anthropic_model=_env("ANTHROPIC_MODEL") or cls.anthropic_model,
            llm_timeout_seconds=float(_env("LLM_TIMEOUT_SECONDS", "45") or 45),
            llm_max_tokens=int(_env("LLM_MAX_TOKENS", "1024") or 1024),
            default_currency=(_env("DEFAULT_CURRENCY", "INR") or "INR").upper(),
            max_upload_bytes=int(float(_env("MAX_UPLOAD_MB", "4") or 4) * 1024 * 1024),
            allowed_origins=origins,
            on_vercel=bool(_env("VERCEL")),
        )


def get_settings() -> Settings:
    # Read on every call so tests (and serverless cold starts) see current env.
    return Settings.from_env()

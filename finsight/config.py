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
    # LLM provider: "anthropic", "openai" (any OpenAI-compatible API), "none",
    # or "auto" (pick whichever key is configured).
    llm_provider: str = "auto"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-5-5"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    llm_timeout_seconds: float = 45.0
    llm_max_tokens: int = 1024

    default_currency: str = "INR"
    max_upload_bytes: int = 4 * 1024 * 1024  # Vercel caps request bodies at 4.5 MB
    max_transactions: int = 5000
    allowed_origins: list[str] = field(default_factory=list)

    @classmethod
    def from_env(cls) -> "Settings":
        origins = [o.strip() for o in _env("ALLOWED_ORIGINS").split(",") if o.strip()]
        return cls(
            llm_provider=_env("LLM_PROVIDER", "auto").lower() or "auto",
            anthropic_api_key=_env("ANTHROPIC_API_KEY"),
            anthropic_model=_env("ANTHROPIC_MODEL", cls.anthropic_model) or cls.anthropic_model,
            openai_api_key=_env("OPENAI_API_KEY"),
            openai_base_url=(_env("OPENAI_BASE_URL", cls.openai_base_url) or cls.openai_base_url).rstrip("/"),
            openai_model=_env("OPENAI_MODEL", cls.openai_model) or cls.openai_model,
            llm_timeout_seconds=float(_env("LLM_TIMEOUT_SECONDS", "45") or 45),
            llm_max_tokens=int(_env("LLM_MAX_TOKENS", "1024") or 1024),
            default_currency=(_env("DEFAULT_CURRENCY", "INR") or "INR").upper(),
            max_upload_bytes=int(float(_env("MAX_UPLOAD_MB", "4") or 4) * 1024 * 1024),
            allowed_origins=origins,
        )


def get_settings() -> Settings:
    # Read on every call so tests (and serverless cold starts) see current env.
    return Settings.from_env()

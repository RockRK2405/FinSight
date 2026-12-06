"""Minimal LLM clients built on httpx.

Plain REST calls keep the serverless bundle small and avoid SDK version drift.
The "openai" provider works with any OpenAI-compatible endpoint: OpenAI, Groq,
OpenRouter, Together, or a local Ollama (http://localhost:11434/v1), which is
what the original app used.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import httpx

from ..config import Settings


class LLMError(RuntimeError):
    pass


@dataclass
class Message:
    role: str  # "user" | "assistant"
    content: str


def normalize_turns(messages: list[Message]) -> list[Message]:
    """Ensure turns alternate user/assistant and start with the user."""
    out: list[Message] = []
    for msg in messages:
        if not msg.content.strip():
            continue
        if not out and msg.role != "user":
            continue
        if out and out[-1].role == msg.role:
            out[-1] = Message(msg.role, f"{out[-1].content}\n\n{msg.content}")
        else:
            out.append(Message(msg.role, msg.content))
    return out


class Provider:
    name: str
    model: str

    def complete(self, system: str, messages: list[Message]) -> str:  # pragma: no cover - interface
        raise NotImplementedError

    @property
    def label(self) -> str:
        return f"{self.name}:{self.model}"


class AnthropicProvider(Provider):
    name = "anthropic"
    url = "https://api.anthropic.com/v1/messages"

    def __init__(self, api_key: str, model: str, timeout: float, max_tokens: int):
        self.api_key, self.model, self.timeout, self.max_tokens = api_key, model, timeout, max_tokens

    def complete(self, system: str, messages: list[Message]) -> str:
        payload = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": system,
            "messages": [{"role": m.role, "content": m.content} for m in normalize_turns(messages)],
        }
        headers = {"x-api-key": self.api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
        data = _post(self.url, payload, headers, self.timeout)
        text = "".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text")
        if not text.strip():
            raise LLMError("The model returned an empty response.")
        return text.strip()


class OpenAICompatibleProvider(Provider):
    name = "openai"

    def __init__(self, api_key: str, base_url: str, model: str, timeout: float, max_tokens: int):
        self.api_key, self.base_url, self.model = api_key, base_url.rstrip("/"), model
        self.timeout, self.max_tokens = timeout, max_tokens

    def complete(self, system: str, messages: list[Message]) -> str:
        payload = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "temperature": 0.3,
            "messages": [{"role": "system", "content": system}]
            + [{"role": m.role, "content": m.content} for m in normalize_turns(messages)],
        }
        headers = {"content-type": "application/json"}
        if self.api_key:
            headers["authorization"] = f"Bearer {self.api_key}"
        data = _post(f"{self.base_url}/chat/completions", payload, headers, self.timeout)
        try:
            text = data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError("Unexpected response format from the model provider.") from exc
        if not text.strip():
            raise LLMError("The model returned an empty response.")
        return text.strip()


def _post(url: str, payload: dict, headers: dict, timeout: float) -> dict:
    try:
        response = httpx.post(url, json=payload, headers=headers, timeout=timeout)
    except httpx.TimeoutException as exc:
        raise LLMError("The AI model took too long to respond.") from exc
    except httpx.HTTPError as exc:
        raise LLMError("Couldn't reach the AI model provider.") from exc
    if response.status_code >= 400:
        detail = ""
        try:
            body = response.json()
            err = body.get("error")
            detail = err.get("message", "") if isinstance(err, dict) else str(err or "")
        except ValueError:
            pass
        status = response.status_code
        if status in (401, 403):
            raise LLMError("The AI provider rejected the API key. Check the server configuration.")
        if status == 429:
            raise LLMError("The AI provider is rate-limiting requests. Please try again shortly.")
        raise LLMError(f"AI provider error ({status}){': ' + detail[:200] if detail else ''}.")
    try:
        return response.json()
    except ValueError as exc:
        raise LLMError("The AI provider returned invalid JSON.") from exc


def get_provider(settings: Settings) -> Optional[Provider]:
    choice = settings.llm_provider
    if choice == "none":
        return None
    if choice in ("anthropic", "auto") and settings.anthropic_api_key:
        return AnthropicProvider(settings.anthropic_api_key, settings.anthropic_model,
                                 settings.llm_timeout_seconds, settings.llm_max_tokens)
    if choice == "openai" or (choice == "auto" and settings.openai_api_key):
        if not settings.openai_api_key and "localhost" not in settings.openai_base_url \
                and "127.0.0.1" not in settings.openai_base_url:
            return None
        return OpenAICompatibleProvider(settings.openai_api_key, settings.openai_base_url, settings.openai_model,
                                        settings.llm_timeout_seconds, settings.llm_max_tokens)
    return None

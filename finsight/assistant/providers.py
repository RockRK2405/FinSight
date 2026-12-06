"""Minimal LLM clients built on httpx.

Plain REST calls keep the serverless bundle small and avoid SDK version drift.
Any OpenAI-compatible endpoint works: FreeLLMAPI (one key in front of many free
provider tiers), OpenAI, Groq, OpenRouter, Gemini's OpenAI endpoint, or a local
Ollama (http://localhost:11434/v1). Claude is supported through the Anthropic API.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlparse

import httpx

from ..config import Settings

log = logging.getLogger("finsight.assistant")

# OpenAI-compatible providers: name -> (default base URL, default model).
OPENAI_COMPATIBLE: dict[str, tuple[str, str]] = {
    # Self-hosted router; "auto" lets it pick a free upstream model and fail over.
    "freellmapi": ("http://localhost:3001/v1", "auto"),
    "openai": ("https://api.openai.com/v1", "gpt-4o-mini"),
}
LOCAL_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}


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


def is_local_url(url: str) -> bool:
    return (urlparse(url).hostname or "") in LOCAL_HOSTS


class Provider:
    name: str
    model: str
    # The model that actually answered, when the provider reports one (e.g. a router).
    served_model: Optional[str] = None

    def complete(self, system: str, messages: list[Message]) -> str:  # pragma: no cover - interface
        raise NotImplementedError

    @property
    def label(self) -> str:
        return f"{self.name}:{self.served_model or self.model}"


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
        data = _json(_post(self.url, payload, headers, self.timeout))
        text = "".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text")
        if not text.strip():
            raise LLMError("The model returned an empty response.")
        return text.strip()


class OpenAICompatibleProvider(Provider):
    def __init__(self, name: str, api_key: str, base_url: str, model: str, timeout: float, max_tokens: int,
                 on_vercel: bool = False):
        self.name, self.api_key, self.base_url, self.model = name, api_key, base_url.rstrip("/"), model
        self.timeout, self.max_tokens, self.on_vercel = timeout, max_tokens, on_vercel
        self.served_model = None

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
        response = _post(f"{self.base_url}/chat/completions", payload, headers, self.timeout,
                         unreachable=self._unreachable_message())
        data = _json(response)
        try:
            text = data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError("Unexpected response format from the model provider.") from exc
        if not text.strip():
            raise LLMError("The model returned an empty response.")
        # FreeLLMAPI names the upstream that answered as "<platform>/<model>".
        routed = response.headers.get("x-routed-via", "").strip()
        if routed:
            self.served_model = routed[:120]
        return text.strip()

    def _unreachable_message(self) -> str:
        message = "Couldn't reach the AI model provider."
        if self.on_vercel and is_local_url(self.base_url):
            message += (" LLM_BASE_URL points to localhost, which a Vercel deployment can't reach:"
                        " set it to your server's public URL.")
        return message


def _post(url: str, payload: dict, headers: dict, timeout: float,
          unreachable: str = "Couldn't reach the AI model provider.") -> httpx.Response:
    try:
        response = httpx.post(url, json=payload, headers=headers, timeout=timeout)
    except httpx.TimeoutException as exc:
        raise LLMError("The AI model took too long to respond.") from exc
    except httpx.HTTPError as exc:
        log.warning("LLM request to %s failed: %s", urlparse(url).netloc, type(exc).__name__)
        raise LLMError(unreachable) from exc
    if response.status_code >= 400:
        detail = ""
        try:
            body = response.json()
            err = body.get("error")
            detail = err.get("message", "") if isinstance(err, dict) else str(err or "")
        except (ValueError, AttributeError):
            pass
        status = response.status_code
        if status in (401, 403):
            raise LLMError("The AI provider rejected the API key. Check the server configuration.")
        if status == 429:
            raise LLMError("The AI provider is rate-limiting requests. Please try again shortly.")
        raise LLMError(f"AI provider error ({status}){': ' + detail[:200] if detail else ''}.")
    return response


def _json(response: httpx.Response) -> dict:
    try:
        data = response.json()
    except ValueError as exc:
        raise LLMError("The AI provider returned invalid JSON.") from exc
    if not isinstance(data, dict):
        raise LLMError("Unexpected response format from the model provider.")
    return data


def _infer_provider(settings: Settings) -> Optional[str]:
    """Pick a provider for LLM_PROVIDER=auto from the keys that are set."""
    key = settings.llm_api_key
    if key:
        if key.startswith("freellmapi-"):
            return "freellmapi"
        if key.startswith("sk-ant-"):
            return "anthropic"
        return "openai"
    if settings.anthropic_api_key:
        return "anthropic"
    if settings.llm_base_url and is_local_url(settings.llm_base_url):
        return "openai"  # a keyless local server such as Ollama
    return None


def get_provider(settings: Settings) -> Optional[Provider]:
    choice = settings.llm_provider
    if choice == "auto":
        choice = _infer_provider(settings)
    if choice in (None, "none"):
        return None

    if choice == "anthropic":
        key = settings.anthropic_api_key or settings.llm_api_key
        if not key:
            return None
        return AnthropicProvider(key, settings.anthropic_model, settings.llm_timeout_seconds, settings.llm_max_tokens)

    if choice not in OPENAI_COMPATIBLE:
        log.warning("Unknown LLM_PROVIDER %r: using the built-in engine.", settings.llm_provider)
        return None
    default_url, default_model = OPENAI_COMPATIBLE[choice]
    base_url = settings.llm_base_url or default_url
    if not settings.llm_api_key and not is_local_url(base_url):
        return None
    return OpenAICompatibleProvider(choice, settings.llm_api_key, base_url, settings.llm_model or default_model,
                                    settings.llm_timeout_seconds, settings.llm_max_tokens,
                                    on_vercel=settings.on_vercel)

"""Chat assistant: an LLM when configured, otherwise the built-in rule engine."""

from __future__ import annotations

import logging

from ..config import Settings
from ..models import Analysis, ChatMessage, ChatResponse
from .context import build_system_prompt
from .providers import LLMError, Message, get_provider
from .rules import answer_with_rules

log = logging.getLogger("finsight.assistant")
MAX_HISTORY_MESSAGES = 12


def answer(question: str, analysis: Analysis, history: list[ChatMessage], settings: Settings) -> ChatResponse:
    provider = get_provider(settings)
    if provider is None:
        return ChatResponse(answer=answer_with_rules(question, analysis), provider="rules")

    messages = [Message(h.role, h.content) for h in history[-MAX_HISTORY_MESSAGES:]]
    messages.append(Message("user", question))
    try:
        text = provider.complete(build_system_prompt(analysis), messages)
        return ChatResponse(answer=text, provider=provider.label)
    except LLMError as exc:
        log.warning("LLM call failed, using rules engine: %s", exc)
        return ChatResponse(
            answer=answer_with_rules(question, analysis),
            provider="rules",
            note=f"{exc} Answered with the built-in engine instead.",
        )

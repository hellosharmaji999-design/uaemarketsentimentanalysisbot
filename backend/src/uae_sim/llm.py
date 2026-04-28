"""Anthropic LLM client wrapper — STUB for Step 1.

Real Anthropic SDK calls are wired in Step 3, gated behind ``settings.use_real_llm``.
Until then, every method raises NotImplementedError so accidental calls fail loud.
"""
from __future__ import annotations

from .config import Settings, settings as default_settings


class LLMClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or default_settings
        # Anthropic client instantiation deferred to Step 3.

    async def call_sonnet(
        self,
        messages: list[dict],
        max_tokens: int = 2048,
        system: str | None = None,
    ) -> dict:
        raise NotImplementedError("LLMClient.call_sonnet wired in Step 3")

    async def call_haiku(
        self,
        messages: list[dict],
        max_tokens: int = 1024,
        system: str | None = None,
    ) -> dict:
        raise NotImplementedError("LLMClient.call_haiku wired in Step 3")

    async def call_with_web_search(
        self,
        query: str,
        max_tokens: int = 2048,
    ) -> dict:
        raise NotImplementedError("LLMClient.call_with_web_search wired in Step 9")


llm = LLMClient()

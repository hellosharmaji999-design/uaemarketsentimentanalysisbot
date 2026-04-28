"""Anthropic LLM client wrapper.

Behaviour:
- ``settings.use_real_llm == False`` (default): returns deterministic-but-varied
  mock responses. Zero API cost. Safe for development and CI.
- ``settings.use_real_llm == True``: real Anthropic API calls with retry,
  timeout, concurrency caps, and per-call logging.

Every call (real or mock) is logged to ``backend/data/llm.log`` with model,
input/output token counts, USD cost estimate, and duration.

Models:
- Sonnet for orchestration / reasoning-heavy steps  -> ``claude-sonnet-4-5``
- Haiku for high-volume bounded tasks               -> ``claude-haiku-4-5``
- Web-search-enabled wrapper lands in Step 9.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import random
import time
from dataclasses import dataclass
from pathlib import Path

from .config import Settings, settings as default_settings


# --- model identifiers --------------------------------------------------------

SONNET_MODEL = "claude-sonnet-4-5"
HAIKU_MODEL = "claude-haiku-4-5"

# Approximate USD-per-million-tokens prices for cost estimation. Replace with
# live prices if/when Anthropic publishes a different schedule. Used only for
# logging/budget estimation, not for billing.
PRICE_USD_PER_MTOK = {
    SONNET_MODEL: {"input": 3.0, "output": 15.0},
    HAIKU_MODEL: {"input": 1.0, "output": 5.0},
}


@dataclass
class LLMResponse:
    text: str
    input_tokens: int
    output_tokens: int
    model: str
    duration_s: float
    cost_usd: float
    mock: bool


# --- logging setup ------------------------------------------------------------

_logger: logging.Logger | None = None


def _get_logger(log_path: Path) -> logging.Logger:
    global _logger
    if _logger is not None:
        return _logger
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("uae_sim.llm")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.FileHandler(log_path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        logger.addHandler(handler)
    _logger = logger
    return logger


# --- mock LLM -----------------------------------------------------------------


class _MockLLM:
    """Deterministic-but-varied responses keyed off prompt content.

    Persona-style prompts return a short first-person blurb seeded by hashing
    the agent's structured fields out of the user message. Generic prompts
    return a structured stub. The point is to keep downstream code paths
    exercising real shapes without burning API credit.
    """

    def respond(self, system: str | None, messages: list[dict], max_tokens: int) -> str:
        joined = json.dumps(messages, sort_keys=True, ensure_ascii=False)
        seed_int = int(hashlib.sha256(joined.encode("utf-8")).hexdigest(), 16) % (2**32)
        rng = random.Random(seed_int)

        user_text = ""
        for m in messages:
            if m.get("role") == "user":
                content = m.get("content", "")
                user_text = content if isinstance(content, str) else str(content)
                break

        if "STRUCTURED PROFILE" in user_text and "first-person persona" in user_text:
            return self._persona(user_text, rng)
        return self._generic(user_text, rng)

    @staticmethod
    def _extract(label: str, blob: str) -> str:
        for line in blob.splitlines():
            stripped = line.strip()
            if stripped.startswith(f"- {label}"):
                _, _, value = stripped.partition(":")
                return value.strip()
        return ""

    def _persona(self, user_text: str, rng: random.Random) -> str:
        nationality = self._extract("nationality cluster", user_text) or "expat"
        emirate = self._extract("emirate", user_text) or "dubai"
        income = self._extract("income tier", user_text) or "aed_5_15k"
        archetype = self._extract("insurance archetype", user_text) or "mandatory_motor"
        primary = self._extract("primary language", user_text) or "english"

        names = {
            "emirati": ["Ahmed", "Mariam", "Khalid", "Shamma", "Rashid", "Hessa"],
            "western_expat": ["Tom", "Sarah", "James", "Emma", "Chris", "Olivia"],
            "arab_expat": ["Omar", "Layla", "Hassan", "Nour", "Karim", "Rana"],
            "south_asian_professional": ["Rahul", "Priya", "Aamir", "Sneha", "Vikram", "Ayesha"],
            "south_asian_working_class": ["Imran", "Suresh", "Ravi", "Asha", "Bilal", "Mohammed"],
            "filipino_se_asian": ["Maria", "John Paul", "Joy", "Mark", "Grace", "Rico"],
            "other": ["Alex", "Anna", "Sami", "Lina", "Yusuf", "Zara"],
        }
        opener_details = {
            "dubai": "the Metro hum on the way to work",
            "abu_dhabi": "the Corniche walk before the heat builds",
            "sharjah": "crossing the bridge into Dubai before the morning jam",
            "northern_emirates": "the quiet drive down E11 from RAK",
        }
        income_pinch = {
            "under_5k": "every dirham is counted before remittance day",
            "aed_5_15k": "the rent renewal letter sits unopened on the counter",
            "aed_15_40k": "the school fees invoice came in heavier than last year",
            "aed_40_80k": "the savings plan contributions are on autopilot but feel slow",
            "aed_80k_plus": "the question now is which assets to actually leave behind",
        }
        archetype_thread = {
            "mandatory_motor": "I just got the renewal SMS and I haven't decided whether to switch.",
            "mandatory_health": "The new clinic near home isn't on my company's network and I'm annoyed.",
            "self_paid_health": "My broker keeps asking about maternity cover; I keep dodging the call.",
            "life_savings": "Someone at work mentioned an education plan and I can't tell if it's a real product or a sales pitch.",
            "home_contents": "After the storm last month I started looking at contents cover for the first time.",
            "specialty": "The valuation on the watch came back higher than the schedule on my policy.",
        }

        name_pool = names.get(nationality, names["other"])
        name = rng.choice(name_pool)
        opener = opener_details.get(emirate, "the morning commute")
        money = income_pinch.get(income, "the budget never quite balances")
        thread = archetype_thread.get(archetype, "")

        body = (
            f"My name is {name}. {opener.capitalize()} is the part of the day that is mine alone. "
            "After that, the day belongs to whoever is messaging the loudest — work, family, the building "
            "watchman, the school WhatsApp group. "
            f"I think in {primary.replace('_', ' ')} when I'm tired and in English when I'm trying to sound "
            "competent, which is most of the time. "
            f"This month, {money}. "
            f"{thread} "
            "Insurance is one of those things I only think about when something forces me to — a renewal, a "
            "neighbour who claimed, a forwarded message from a cousin. "
            "I don't trust glossy brochures. I trust the friend who actually had to make a claim and tell me "
            "honestly whether the company picked up the phone. "
            "Tonight I'll cook, scroll a little, and put off the renewal one more day. "
            f"[mock-persona seed={hashlib.md5(user_text.encode()).hexdigest()[:8]}]"
        )
        return body

    def _generic(self, user_text: str, rng: random.Random) -> str:
        return json.dumps(
            {
                "mock": True,
                "note": "Set USE_REAL_LLM=true in .env to exercise the real model.",
                "echo_chars": len(user_text),
            }
        )


_mock = _MockLLM()


# --- real Anthropic client (lazily imported) ----------------------------------


_anthropic_client = None


def _get_anthropic_client(api_key: str):
    global _anthropic_client
    if _anthropic_client is None:
        from anthropic import AsyncAnthropic  # local import to avoid hard dep at stub time

        if not api_key:
            raise RuntimeError(
                "USE_REAL_LLM=true but ANTHROPIC_API_KEY is empty. Set it in .env."
            )
        _anthropic_client = AsyncAnthropic(api_key=api_key)
    return _anthropic_client


# --- the client ---------------------------------------------------------------


class LLMClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or default_settings
        self._sonnet_sem = asyncio.Semaphore(self.settings.max_concurrent_sonnet)
        self._haiku_sem = asyncio.Semaphore(self.settings.max_concurrent_haiku)

    async def call_sonnet(
        self,
        messages: list[dict],
        max_tokens: int = 2048,
        system: str | None = None,
    ) -> LLMResponse:
        async with self._sonnet_sem:
            return await self._call(SONNET_MODEL, messages, max_tokens, system)

    async def call_haiku(
        self,
        messages: list[dict],
        max_tokens: int = 1024,
        system: str | None = None,
    ) -> LLMResponse:
        async with self._haiku_sem:
            return await self._call(HAIKU_MODEL, messages, max_tokens, system)

    async def call_with_web_search(
        self,
        query: str,
        max_tokens: int = 2048,
    ) -> LLMResponse:
        raise NotImplementedError("Web-search-enabled call wired in Step 9")

    # --- internals ---

    async def _call(
        self,
        model: str,
        messages: list[dict],
        max_tokens: int,
        system: str | None,
    ) -> LLMResponse:
        log_path = self.settings.data_dir / "llm.log"
        logger = _get_logger(log_path)

        if not self.settings.use_real_llm:
            return await self._call_mock(model, messages, max_tokens, system, logger)

        return await self._call_real(model, messages, max_tokens, system, logger)

    async def _call_mock(
        self,
        model: str,
        messages: list[dict],
        max_tokens: int,
        system: str | None,
        logger: logging.Logger,
    ) -> LLMResponse:
        t0 = time.perf_counter()
        await asyncio.sleep(0.01)  # simulate a tiny bit of latency
        text = _mock.respond(system, messages, max_tokens)
        dt = time.perf_counter() - t0
        in_toks = sum(len(json.dumps(m)) for m in messages) // 4 + (len(system or "") // 4)
        out_toks = len(text) // 4
        cost = self._estimate_cost(model, in_toks, out_toks)
        logger.info(
            f"MOCK model={model} in_toks={in_toks} out_toks={out_toks} "
            f"cost_usd={cost:.6f} duration_s={dt:.3f}"
        )
        return LLMResponse(
            text=text,
            input_tokens=in_toks,
            output_tokens=out_toks,
            model=model,
            duration_s=dt,
            cost_usd=cost,
            mock=True,
        )

    async def _call_real(
        self,
        model: str,
        messages: list[dict],
        max_tokens: int,
        system: str | None,
        logger: logging.Logger,
    ) -> LLMResponse:
        client = _get_anthropic_client(self.settings.anthropic_api_key)
        timeout = self.settings.llm_timeout_seconds
        max_retries = self.settings.llm_max_retries
        last_exc: Exception | None = None

        for attempt in range(max_retries + 1):
            t0 = time.perf_counter()
            try:
                kwargs: dict = {"model": model, "max_tokens": max_tokens, "messages": messages}
                if system is not None:
                    kwargs["system"] = system
                resp = await asyncio.wait_for(client.messages.create(**kwargs), timeout=timeout)
                dt = time.perf_counter() - t0
                text = "".join(
                    block.text for block in resp.content if getattr(block, "type", None) == "text"
                )
                in_toks = resp.usage.input_tokens
                out_toks = resp.usage.output_tokens
                cost = self._estimate_cost(model, in_toks, out_toks)
                logger.info(
                    f"REAL model={model} in_toks={in_toks} out_toks={out_toks} "
                    f"cost_usd={cost:.6f} duration_s={dt:.3f} attempt={attempt + 1}"
                )
                return LLMResponse(
                    text=text,
                    input_tokens=in_toks,
                    output_tokens=out_toks,
                    model=model,
                    duration_s=dt,
                    cost_usd=cost,
                    mock=False,
                )
            except Exception as exc:  # noqa: BLE001 — we genuinely retry on anything API-level
                dt = time.perf_counter() - t0
                last_exc = exc
                logger.info(
                    f"REAL_FAIL model={model} attempt={attempt + 1} "
                    f"duration_s={dt:.3f} error={type(exc).__name__}: {exc}"
                )
                if attempt >= max_retries:
                    break
                # exponential backoff with jitter
                await asyncio.sleep((2**attempt) + random.random())

        assert last_exc is not None
        raise last_exc

    @staticmethod
    def _estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
        prices = PRICE_USD_PER_MTOK.get(model, {"input": 0.0, "output": 0.0})
        return (input_tokens * prices["input"] + output_tokens * prices["output"]) / 1_000_000


llm = LLMClient()

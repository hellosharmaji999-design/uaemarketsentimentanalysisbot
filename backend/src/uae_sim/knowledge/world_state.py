"""Runtime world-state enrichment.

When ``settings.use_real_llm`` is True, performs a Sonnet call with the
Anthropic web_search tool to gather current UAE news, cultural-moment
signals, category trends, and competitor activity, then parses them into
a typed ``WorldState``.

When ``settings.use_real_llm`` is False (the default — honours the user's
standing 'no API calls' rule), returns a hardcoded WorldState so the
pipeline has a stable input shape and zero API cost.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone

from ..config import settings
from ..llm import llm
from ..models import Brief, WorldState


_WS_PROMPT = """You are a UAE marketing intelligence analyst. Use web search to
build a concise current-state snapshot for a UAE insurance marketing simulation.

Output strictly valid JSON with these keys:
- current_news_summary: 1-3 sentences on what is moving in UAE insurance right now.
- cultural_moment: 1-2 sentences on the current UAE cultural moment (Ramadan?
  summer? back-to-school? National Day approaching?).
- category_signals: array of 2-5 short bullet strings on insurance category trends.
- recent_competitor_activity: array of 2-5 short bullet strings on what UAE
  insurance competitors are running.

Do not invent facts. If a search yields nothing for a section, return a generic
but honest placeholder. No markdown fences. JSON only.
"""


def _parse_world_json(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```\s*$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if not m:
            raise ValueError(f"No JSON in world-state output: {text!r}")
        return json.loads(m.group(0))


def _stub_world_state() -> WorldState:
    return WorldState(
        current_news_summary=(
            "[STUB] UAE insurance regulator continues digitalisation push; "
            "motor-rate competition remains intense; health-insurance maternity "
            "and chronic-care benefits are the main differentiators."
        ),
        cultural_moment=(
            "[STUB] Approaching summer travel season; remittance flows up "
            "ahead of school-year start; Ramadan recently concluded."
        ),
        category_signals=[
            "[STUB] Aggregators dominate motor acquisition.",
            "[STUB] Bancassurance dominates life/savings.",
            "[STUB] TikTok creator content rising for Filipino and SA audiences.",
        ],
        recent_competitor_activity=[
            "[STUB] Generic competitor running a price-led motor campaign.",
            "[STUB] Generic bank running an education-savings push.",
        ],
        fetched_at=datetime.now(timezone.utc),
    )


async def fetch_world_state(brief: Brief) -> WorldState:
    """Real Sonnet+web-search call when use_real_llm is True; stub otherwise."""
    if not settings.use_real_llm:
        return _stub_world_state()

    try:
        response = await llm.call_with_web_search(_WS_PROMPT, max_tokens=1500)
        parsed = _parse_world_json(response.text)
    except Exception:
        # If the real call fails for any reason, fall back to the stub
        # rather than crash the whole pipeline. The stage_started log
        # tracks the difference.
        return _stub_world_state()

    return WorldState(
        current_news_summary=str(parsed.get("current_news_summary", "")).strip(),
        cultural_moment=str(parsed.get("cultural_moment", "")).strip(),
        category_signals=[str(x).strip() for x in parsed.get("category_signals", []) if x],
        recent_competitor_activity=[
            str(x).strip() for x in parsed.get("recent_competitor_activity", []) if x
        ],
        fetched_at=datetime.now(timezone.utc),
    )

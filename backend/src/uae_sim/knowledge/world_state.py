"""Runtime world-state enrichment.

In Step 9 this will perform a real Anthropic web-search call to fetch current
UAE news, cultural-moment signals, category trends, and competitor activity.
For Step 2 we return a hardcoded WorldState so downstream code has a stable
input shape to develop against — no API calls.
"""
from __future__ import annotations

from datetime import datetime, timezone

from ..models import Brief, WorldState


async def fetch_world_state(brief: Brief) -> WorldState:
    """Stub. Real web-search-enabled implementation lands in Step 9."""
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

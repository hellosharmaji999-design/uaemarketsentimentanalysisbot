"""Stage 1 — Idea generator (generate mode).

Takes a goal_text + brand context + target segments + world state and
returns 20+ varied candidate ideas. Stage 1 outputs a wide net; the
downstream pipeline runs on a diverse subset (`select_diverse`).
"""
from __future__ import annotations

import json
import re

from ..knowledge import KnowledgeBase, load_knowledge
from ..llm import LLMResponse, llm
from ..models import Brief, GeneratedIdea, WorldState
from ..prompts import load_prompt


_JSON_RE = re.compile(r"\{.*\}", re.DOTALL)


def _world_state_block(ws: WorldState | None) -> str:
    if ws is None:
        return "(none provided)"
    parts: list[str] = []
    if ws.current_news_summary:
        parts.append(f"News: {ws.current_news_summary}")
    if ws.cultural_moment:
        parts.append(f"Cultural moment: {ws.cultural_moment}")
    if ws.category_signals:
        parts.append("Category signals: " + "; ".join(ws.category_signals))
    if ws.recent_competitor_activity:
        parts.append("Competitor activity: " + "; ".join(ws.recent_competitor_activity))
    return "\n".join(parts) if parts else "(none provided)"


def _format_user(brief: Brief, world_state: WorldState | None) -> str:
    template_doc = load_prompt("generator")
    return template_doc["user_template"].format(
        goal_text=brief.goal_text or "(none)",
        brand_context=brief.brand_context or "(none)",
        target_segments=", ".join(brief.target_segments or []) or "(none)",
        world_state_block=_world_state_block(world_state),
    )


def _parse_json(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```\s*$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        m = _JSON_RE.search(cleaned)
        if not m:
            raise ValueError(f"No JSON object in generator output: {text!r}")
        return json.loads(m.group(0))


async def run_generate(
    brief: Brief,
    kb: KnowledgeBase | None = None,
    world_state: WorldState | None = None,
) -> tuple[list[GeneratedIdea], list[dict], LLMResponse]:
    """Generate ideas. Returns (typed list, raw dicts with angle/rationale, llm response)."""
    template_doc = load_prompt("generator")
    user_msg = _format_user(brief, world_state)
    response = await llm.call_sonnet(
        messages=[{"role": "user", "content": user_msg}],
        max_tokens=int(template_doc.get("max_tokens", 2400)),
        system=template_doc["system"],
    )
    parsed = _parse_json(response.text)
    raw_ideas = parsed.get("ideas", [])
    typed: list[GeneratedIdea] = []
    cleaned: list[dict] = []
    for i, raw in enumerate(raw_ideas):
        idea_id = str(raw.get("id") or f"idea_{i + 1}")
        text = str(raw.get("text", "")).strip()
        if not text:
            continue
        angle = str(raw.get("angle", "")).strip()
        rationale = str(raw.get("rationale", "")).strip()
        typed.append(GeneratedIdea(id=idea_id, text=text, rationale=rationale))
        cleaned.append({"id": idea_id, "text": text, "angle": angle, "rationale": rationale})
    return typed, cleaned, response


# --- diversity-aware subset selection -----------------------------------------


def select_diverse(ideas: list[dict], n: int = 6) -> list[dict]:
    """Pick up to `n` ideas covering distinct angles.

    Greedy: take the first occurrence of each angle until we hit `n`. If
    angles run out, fall back to first-come.
    """
    if not ideas:
        return []
    seen_angles: set[str] = set()
    picked: list[dict] = []
    for idea in ideas:
        angle = (idea.get("angle") or "").lower().strip()
        if angle and angle not in seen_angles:
            seen_angles.add(angle)
            picked.append(idea)
        if len(picked) >= n:
            return picked
    # Fill remaining slots from un-picked ideas.
    remaining = [i for i in ideas if i not in picked]
    while len(picked) < n and remaining:
        picked.append(remaining.pop(0))
    return picked

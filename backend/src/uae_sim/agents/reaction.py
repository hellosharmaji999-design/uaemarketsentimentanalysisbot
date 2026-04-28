"""Single-agent reaction — the smallest testable unit of the engine.

Given an `Agent` and a stimulus string, ask Haiku (or the mock LLM) to roleplay
the agent reacting and return a structured `AgentReaction`.

Idea ids: when the caller does not have one (e.g. ad-hoc CLI testing), we
derive a stable hash from the stimulus so repeated runs against the same text
are linkable.
"""
from __future__ import annotations

import hashlib
import json
import re

from ..knowledge import KnowledgeBase, load_knowledge
from ..llm import LLMResponse, llm
from ..models import Agent, AgentReaction, WorldState
from ..prompts import load_prompt


def stimulus_idea_id(stimulus: str) -> str:
    return "stim_" + hashlib.sha256(stimulus.encode("utf-8")).hexdigest()[:16]


def _world_context(world_state: WorldState | None) -> str:
    if world_state is None:
        return "(none provided)"
    parts = []
    if world_state.current_news_summary:
        parts.append(f"News: {world_state.current_news_summary}")
    if world_state.cultural_moment:
        parts.append(f"Cultural moment: {world_state.cultural_moment}")
    if world_state.category_signals:
        parts.append("Category signals: " + "; ".join(world_state.category_signals))
    if world_state.recent_competitor_activity:
        parts.append("Competitor activity: " + "; ".join(world_state.recent_competitor_activity))
    return "\n".join(parts) if parts else "(none provided)"


def _format_user(agent: Agent, stimulus: str, world_state: WorldState | None, kb: KnowledgeBase) -> str:
    template_doc = load_prompt("agent_reaction")
    nat = kb.nationalities[agent.nationality.value]
    arch = kb.archetypes[agent.archetype.value]

    secondaries = (
        ", ".join(
            f"{s.language.value} ({s.proficiency.value})" for s in agent.language_profile.secondaries
        )
        or "none"
    )
    narrative = agent.narrative.strip() or "(no narrative on file)"

    return template_doc["user_template"].format(
        agent_id=agent.id,
        nationality=agent.nationality.value,
        nationality_name=nat.name,
        emirate=agent.emirate.value,
        income_tier=agent.income_tier.value,
        residency=agent.residency.value,
        archetype=agent.archetype.value,
        archetype_name=arch.name,
        primary_language=agent.language_profile.primary.value,
        secondary_languages=secondaries,
        narrative=narrative,
        world_context=_world_context(world_state),
        stimulus=stimulus,
    )


_JSON_RE = re.compile(r"\{.*\}", re.DOTALL)


def _parse_reaction_json(text: str) -> dict:
    """Tolerant JSON extraction: strip fences, take first {...} block."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```\s*$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = _JSON_RE.search(cleaned)
        if not match:
            raise ValueError(f"No JSON object found in reaction text: {text!r}")
        return json.loads(match.group(0))


async def get_agent_reaction(
    agent: Agent,
    stimulus: str,
    world_state: WorldState | None = None,
    kb: KnowledgeBase | None = None,
) -> tuple[AgentReaction, LLMResponse]:
    """Run one agent against one stimulus.

    Returns (AgentReaction, raw LLMResponse) so the caller can track cost.
    """
    knowledge = kb or load_knowledge()
    template_doc = load_prompt("agent_reaction")
    user_msg = _format_user(agent, stimulus, world_state, knowledge)

    response = await llm.call_haiku(
        messages=[{"role": "user", "content": user_msg}],
        max_tokens=int(template_doc.get("max_tokens", 400)),
        system=template_doc["system"],
    )

    parsed = _parse_reaction_json(response.text)
    sentiment = float(parsed["sentiment_score"])
    action = float(parsed["action_likelihood"])
    sentiment = max(-1.0, min(1.0, sentiment))
    action = max(0.0, min(1.0, action))

    reaction = AgentReaction(
        agent_id=agent.id,
        idea_id=stimulus_idea_id(stimulus),
        reaction_text=str(parsed["reaction_text"]).strip(),
        sentiment_score=sentiment,
        action_likelihood=action,
        segment_tags=[str(t) for t in parsed.get("segment_tags", [])][:3],
    )
    return reaction, response

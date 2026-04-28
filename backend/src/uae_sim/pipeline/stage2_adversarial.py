"""Stage 2 — Adversarial gauntlet.

Pick a small panel of demographically-diverse critic agents, ask each to break
the idea, aggregate their objections / cultural flags / survival verdicts.

Critic-selection strategy:
- Always cover every nationality cluster present in the input pool (one agent
  per cluster, picked with archetype/language diversity in mind).
- Then fill remaining slots so archetype coverage is maximised, then language.
- Cap at `max_critics` (default 10) — Step 5 calls for 8-12 critics; 10 hits
  the middle while keeping cost predictable.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import re
from collections import Counter

from ..knowledge import KnowledgeBase, load_knowledge
from ..llm import LLMResponse, llm
from ..models import AdversarialResult, Agent, WorldState
from ..prompts import load_prompt


def idea_id_for(idea: str) -> str:
    return "idea_" + hashlib.sha256(idea.encode("utf-8")).hexdigest()[:16]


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


def _format_user(agent: Agent, idea: str, world_state: WorldState | None, kb: KnowledgeBase) -> str:
    template_doc = load_prompt("critic")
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
        idea=idea,
    )


_JSON_RE = re.compile(r"\{.*\}", re.DOTALL)


def _parse_critic_json(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```\s*$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        m = _JSON_RE.search(cleaned)
        if not m:
            raise ValueError(f"No JSON object found in critic output: {text!r}")
        return json.loads(m.group(0))


# --- critic selection ---------------------------------------------------------


def select_critics(agents: list[Agent], max_critics: int = 10) -> list[Agent]:
    """Pick up to `max_critics` agents covering nationality, archetype, language."""
    if not agents:
        return []

    # Bucket by nationality so the first pass guarantees one critic per cluster.
    by_nat: dict[str, list[Agent]] = {}
    for a in agents:
        by_nat.setdefault(a.nationality.value, []).append(a)

    picked: list[Agent] = []
    archetypes_seen: Counter[str] = Counter()
    languages_seen: Counter[str] = Counter()

    def _score(agent: Agent) -> tuple[int, int]:
        # Lower score = better (less-seen archetype, less-seen primary language).
        return (
            archetypes_seen[agent.archetype.value],
            languages_seen[agent.language_profile.primary.value],
        )

    # Round 1: one per nationality cluster.
    for nat in sorted(by_nat.keys()):
        candidates = sorted(by_nat[nat], key=_score)
        a = candidates[0]
        picked.append(a)
        archetypes_seen[a.archetype.value] += 1
        languages_seen[a.language_profile.primary.value] += 1

    # Round 2: fill remaining slots greedily for archetype/language diversity.
    remaining = [a for a in agents if a not in picked]
    while len(picked) < max_critics and remaining:
        remaining.sort(key=_score)
        a = remaining.pop(0)
        picked.append(a)
        archetypes_seen[a.archetype.value] += 1
        languages_seen[a.language_profile.primary.value] += 1

    return picked[:max_critics]


# --- main entry point ---------------------------------------------------------


async def _critique_one(
    agent: Agent, idea: str, world_state: WorldState | None, kb: KnowledgeBase
) -> tuple[Agent, dict, LLMResponse]:
    template_doc = load_prompt("critic")
    user_msg = _format_user(agent, idea, world_state, kb)
    response = await llm.call_haiku(
        messages=[{"role": "user", "content": user_msg}],
        max_tokens=int(template_doc.get("max_tokens", 500)),
        system=template_doc["system"],
    )
    parsed = _parse_critic_json(response.text)
    return agent, parsed, response


async def run_adversarial(
    idea: str,
    kb: KnowledgeBase | None,
    agents: list[Agent],
    world_state: WorldState | None = None,
    max_critics: int = 10,
) -> tuple[AdversarialResult, list[dict], float]:
    """Run the adversarial gauntlet for one idea.

    Returns (aggregated AdversarialResult, per-critic detail rows, total_cost_usd).
    The detail rows are returned so the runner can persist them to run_events.
    """
    knowledge = kb or load_knowledge()
    critics = select_critics(agents, max_critics=max_critics)
    if not critics:
        raise ValueError("No agents available for adversarial gauntlet")

    results = await asyncio.gather(
        *(_critique_one(a, idea, world_state, knowledge) for a in critics)
    )

    survival = 0
    objections: list[str] = []
    flags: list[str] = []
    detail_rows: list[dict] = []
    total_cost = 0.0

    for agent, parsed, resp in results:
        survives = bool(parsed.get("would_survive", False))
        if survives:
            survival += 1
        critic_objs = [str(o) for o in parsed.get("objections", []) if o][:3]
        critic_flags = [str(f) for f in parsed.get("cultural_flags", []) if f][:3]
        objections.extend(critic_objs)
        flags.extend(critic_flags)
        total_cost += resp.cost_usd
        detail_rows.append(
            {
                "agent_id": agent.id,
                "nationality": agent.nationality.value,
                "emirate": agent.emirate.value,
                "income_tier": agent.income_tier.value,
                "archetype": agent.archetype.value,
                "primary_language": agent.language_profile.primary.value,
                "would_survive": survives,
                "objections": critic_objs,
                "cultural_flags": critic_flags,
                "cost_usd": resp.cost_usd,
                "mock": resp.mock,
            }
        )

    aggregated = AdversarialResult(
        idea_id=idea_id_for(idea),
        survival_count=survival,
        total_critics=len(critics),
        objections=objections,
        cultural_flags=flags,
    )
    return aggregated, detail_rows, total_cost

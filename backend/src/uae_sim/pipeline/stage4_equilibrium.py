"""Stage 4 — Equilibrium simulation.

Drop one idea into a synthetic 50-agent social network and run R rounds.
In each round every agent makes one Haiku call where it sees:
- the idea text
- its own previous-round position (empty in round 1)
- what its immediate graph neighbours said last round

Aggregate per-round sentiment trajectories per idea, plus polarisation
metrics (std-dev of sentiment) and segment-level "amplifier vs killer"
counts (whose sentiment grew vs shrank vs flipped).
"""
from __future__ import annotations

import asyncio
import json
import re
import statistics
from collections import defaultdict
from typing import Iterable

from ..knowledge import KnowledgeBase, load_knowledge
from ..llm import LLMResponse, llm
from ..models import Agent, EquilibriumResult, WorldState
from ..prompts import load_prompt
from ..agents.network import build_social_network, network_summary


# --- input helpers ------------------------------------------------------------


def _normalise_ideas(ideas: list[dict | str]) -> list[dict]:
    out: list[dict] = []
    for i, raw in enumerate(ideas):
        if isinstance(raw, str):
            out.append({"id": f"idea_{i + 1}", "text": raw})
        else:
            out.append({"id": str(raw.get("id") or f"idea_{i + 1}"), "text": str(raw["text"])})
    if not out:
        raise ValueError("Equilibrium needs at least one idea")
    return out


def _world_context(world_state: WorldState | None) -> str:
    if world_state is None:
        return "(none provided)"
    parts: list[str] = []
    if world_state.current_news_summary:
        parts.append(f"News: {world_state.current_news_summary}")
    if world_state.cultural_moment:
        parts.append(f"Cultural moment: {world_state.cultural_moment}")
    return "\n".join(parts) if parts else "(none provided)"


def _format_user(
    agent: Agent,
    idea: dict,
    round_num: int,
    total_rounds: int,
    prev_self: dict | None,
    neighbours: list[dict],
    kb: KnowledgeBase,
) -> str:
    template_doc = load_prompt("equilibrium")
    nat = kb.nationalities[agent.nationality.value]
    if prev_self is None:
        prev_self_str = "(round 1 — no previous position yet)"
    else:
        prev_self_str = (
            f"sentiment_score={prev_self['sentiment_score']:+.2f}, "
            f"action_likelihood={prev_self['action_likelihood']:.2f}\n"
            f"reasoning: {prev_self.get('reasoning', '').strip()}"
        )
    if not neighbours:
        nbr_block = "(round 1 — neighbours have not spoken yet)"
    else:
        nbr_lines: list[str] = []
        for nb in neighbours:
            nbr_lines.append(
                f"- {nb['nationality']}/{nb['emirate']}/{nb['archetype']}: "
                f"sentiment={nb['sentiment_score']:+.2f} action={nb['action_likelihood']:.2f}  "
                f"\"{nb.get('reasoning', '').strip()[:120]}\""
            )
        nbr_block = "\n".join(nbr_lines)

    return template_doc["user_template"].format(
        agent_id=agent.id,
        nationality=agent.nationality.value,
        nationality_name=nat.name,
        emirate=agent.emirate.value,
        income_tier=agent.income_tier.value,
        archetype=agent.archetype.value,
        primary_language=agent.language_profile.primary.value,
        round_num=round_num,
        total_rounds=total_rounds,
        idea=idea["text"],
        prev_self=prev_self_str,
        neighbours_block=nbr_block,
    )


# --- parsing ------------------------------------------------------------------


_JSON_RE = re.compile(r"\{.*\}", re.DOTALL)


def _parse_round_json(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```\s*$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        m = _JSON_RE.search(cleaned)
        if not m:
            raise ValueError(f"No JSON in equilibrium round output: {text!r}")
        return json.loads(m.group(0))


def _coerce_position(parsed: dict) -> dict:
    s = float(parsed.get("sentiment_score", 0.0))
    a = float(parsed.get("action_likelihood", 0.5))
    s = max(-1.0, min(1.0, s))
    a = max(0.0, min(1.0, a))
    return {
        "sentiment_score": round(s, 3),
        "action_likelihood": round(a, 3),
        "reasoning": str(parsed.get("reasoning", "")).strip()[:280],
    }


# --- single-round driver ------------------------------------------------------


async def _round_call(
    agent: Agent,
    idea: dict,
    round_num: int,
    total_rounds: int,
    prev_self: dict | None,
    neighbours: list[dict],
    kb: KnowledgeBase,
) -> tuple[Agent, dict, LLMResponse]:
    template_doc = load_prompt("equilibrium")
    user_msg = _format_user(
        agent, idea, round_num, total_rounds, prev_self, neighbours, kb
    )
    response = await llm.call_haiku(
        messages=[{"role": "user", "content": user_msg}],
        max_tokens=int(template_doc.get("max_tokens", 250)),
        system=template_doc["system"],
    )
    return agent, _coerce_position(_parse_round_json(response.text)), response


# --- main entry point ---------------------------------------------------------


async def run_equilibrium_for_idea(
    idea: dict,
    agents: list[Agent],
    kb: KnowledgeBase,
    world_state: WorldState | None,
    rounds: int = 4,
    network_size: int = 50,
    seed: int | None = None,
) -> tuple[list[dict], dict, float]:
    """Run R-round equilibrium on one idea.

    Returns (round_summaries, detail, total_cost_usd).
    """
    g = build_social_network(agents, size=network_size, seed=seed)
    sampled = [data["agent"] for _, data in g.nodes(data=True)]
    sampled_by_id = {a.id: a for a in sampled}

    # positions[agent_id][round_idx] = {sentiment_score, action_likelihood, reasoning, nationality, emirate, archetype}
    positions: dict[str, list[dict]] = {a.id: [] for a in sampled}

    total_cost = 0.0

    for round_num in range(1, rounds + 1):
        # Build the "what neighbours said last round" map BEFORE calling.
        prev_neighbours: dict[str, list[dict]] = {}
        for a in sampled:
            if round_num == 1:
                prev_neighbours[a.id] = []
                continue
            nbrs: list[dict] = []
            for nbr_id in g.neighbors(a.id):
                last = positions[nbr_id][-1] if positions[nbr_id] else None
                if last is None:
                    continue
                nb_agent = sampled_by_id[nbr_id]
                nbrs.append(
                    {
                        "nationality": nb_agent.nationality.value,
                        "emirate": nb_agent.emirate.value,
                        "archetype": nb_agent.archetype.value,
                        "sentiment_score": last["sentiment_score"],
                        "action_likelihood": last["action_likelihood"],
                        "reasoning": last.get("reasoning", ""),
                    }
                )
            # Cap neighbour list at 6 to keep prompts bounded.
            prev_neighbours[a.id] = nbrs[:6]

        # Fan out one call per agent for this round.
        tasks = [
            _round_call(
                agent=a,
                idea=idea,
                round_num=round_num,
                total_rounds=rounds,
                prev_self=positions[a.id][-1] if positions[a.id] else None,
                neighbours=prev_neighbours[a.id],
                kb=kb,
            )
            for a in sampled
        ]
        results = await asyncio.gather(*tasks)

        for agent, pos, resp in results:
            total_cost += resp.cost_usd
            pos_with_meta = {
                **pos,
                "agent_id": agent.id,
                "nationality": agent.nationality.value,
                "emirate": agent.emirate.value,
                "archetype": agent.archetype.value,
                "income_tier": agent.income_tier.value,
            }
            positions[agent.id].append(pos_with_meta)

    # Build per-round summaries: mean & std sentiment, segment breakdown.
    summaries: list[dict] = []
    for r in range(rounds):
        round_positions = [positions[aid][r] for aid in positions]
        senti = [p["sentiment_score"] for p in round_positions]
        action = [p["action_likelihood"] for p in round_positions]

        # Per-segment means.
        nat_buckets: dict[str, list[float]] = defaultdict(list)
        arch_buckets: dict[str, list[float]] = defaultdict(list)
        for p in round_positions:
            nat_buckets[p["nationality"]].append(p["sentiment_score"])
            arch_buckets[p["archetype"]].append(p["sentiment_score"])
        nat_mean = {k: round(sum(v) / len(v), 3) for k, v in nat_buckets.items()}
        arch_mean = {k: round(sum(v) / len(v), 3) for k, v in arch_buckets.items()}

        summaries.append(
            {
                "round": r + 1,
                "mean_sentiment": round(sum(senti) / len(senti), 3),
                "std_sentiment": round(
                    statistics.pstdev(senti) if len(senti) > 1 else 0.0, 3
                ),
                "mean_action_likelihood": round(sum(action) / len(action), 3),
                "by_nationality_mean_sentiment": nat_mean,
                "by_archetype_mean_sentiment": arch_mean,
                "min_sentiment": round(min(senti), 3),
                "max_sentiment": round(max(senti), 3),
            }
        )

    # Amplifiers vs killers: who moved + and who moved -, by segment.
    amplifiers = 0
    killers = 0
    flips_pos = 0  # negative-to-positive flips
    flips_neg = 0
    nat_change: dict[str, list[float]] = defaultdict(list)
    arch_change: dict[str, list[float]] = defaultdict(list)
    for aid, hist in positions.items():
        delta = hist[-1]["sentiment_score"] - hist[0]["sentiment_score"]
        if delta > 0.15:
            amplifiers += 1
        elif delta < -0.15:
            killers += 1
        if hist[0]["sentiment_score"] < 0 < hist[-1]["sentiment_score"]:
            flips_pos += 1
        if hist[0]["sentiment_score"] > 0 > hist[-1]["sentiment_score"]:
            flips_neg += 1
        nat_change[hist[0]["nationality"]].append(delta)
        arch_change[hist[0]["archetype"]].append(delta)

    # Verdict heuristic. Split by polarisation, drift, and segment-divergence.
    final = summaries[-1]
    initial = summaries[0]
    delta_mean = final["mean_sentiment"] - initial["mean_sentiment"]
    nat_deltas = [sum(v) / len(v) for v in nat_change.values() if v]
    nat_spread = (max(nat_deltas) - min(nat_deltas)) if len(nat_deltas) >= 2 else 0.0

    if final["std_sentiment"] >= 0.30 and abs(final["mean_sentiment"]) < 0.2:
        verdict = "viral but polarising"
    elif nat_spread >= 0.30:
        verdict = "polarises along nationality lines"
    elif delta_mean > 0.10:
        verdict = "stable acceptance — grew through rounds"
    elif delta_mean < -0.10:
        verdict = "fades after exposure — neighbours killed it"
    elif final["std_sentiment"] >= 0.25 and final["mean_sentiment"] > 0.1:
        verdict = "broadly positive but contested at the edges"
    elif final["std_sentiment"] < 0.15 and abs(final["mean_sentiment"]) < 0.15:
        verdict = "flat — no social mass"
    else:
        verdict = "mild drift toward consensus"

    detail = {
        "idea": idea,
        "rounds": rounds,
        "network": network_summary(g),
        "summaries": summaries,
        "amplifiers": amplifiers,
        "killers": killers,
        "flips_to_positive": flips_pos,
        "flips_to_negative": flips_neg,
        "nationality_delta_mean": {
            k: round(sum(v) / len(v), 3) for k, v in nat_change.items()
        },
        "archetype_delta_mean": {
            k: round(sum(v) / len(v), 3) for k, v in arch_change.items()
        },
        "verdict": verdict,
        "agent_trajectories": positions,
    }

    return summaries, detail, total_cost


async def run_equilibrium(
    ideas: list[dict | str],
    kb: KnowledgeBase | None,
    agents: list[Agent],
    world_state: WorldState | None = None,
    rounds: int = 4,
    network_size: int = 50,
    seed: int | None = None,
) -> tuple[EquilibriumResult, list[dict], float]:
    """Run equilibrium for each idea independently. Returns aggregated result."""
    canonical = _normalise_ideas(ideas)
    knowledge = kb or load_knowledge()

    trajectories: dict[str, list[dict]] = {}
    details: list[dict] = []
    total_cost = 0.0
    for idea in canonical:
        summaries, detail, cost = await run_equilibrium_for_idea(
            idea=idea,
            agents=agents,
            kb=knowledge,
            world_state=world_state,
            rounds=rounds,
            network_size=network_size,
            seed=seed,
        )
        trajectories[idea["id"]] = summaries
        details.append(detail)
        total_cost += cost

    return EquilibriumResult(idea_trajectories=trajectories), details, total_cost

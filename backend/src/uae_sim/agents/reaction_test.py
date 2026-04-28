"""CLI sanity check for single-agent reactions.

Usage:
    uv run python -m uae_sim.agents.reaction_test \
        --stimulus "Insurance Co.: Share a pet photo with #InsuredAndLoved, win a Mercedes." --n 5

Picks N random agents from the seeded DB, runs reactions in parallel, prints
each one with its sentiment / action / tags / cost.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import random
import sys

from ..config import settings
from ..db import get_connection, init_db
from ..knowledge import load_knowledge
from ..models import Agent, LanguageProfile
from .reaction import get_agent_reaction


async def _load_random_agents(n: int, seed: int | None) -> list[Agent]:
    async with get_connection() as db:
        async with db.execute(
            "SELECT id, archetype, nationality, income_tier, emirate, residency, "
            "language_profile_json, narrative, behavioral_notes, created_at FROM agents"
        ) as cur:
            rows = await cur.fetchall()
    if not rows:
        print("No agents in DB. Run: uv run python -m uae_sim.agents.seed_db --n 200", file=sys.stderr)
        sys.exit(2)
    rng = random.Random(seed)
    chosen = rng.sample(rows, k=min(n, len(rows)))
    agents: list[Agent] = []
    for r in chosen:
        agents.append(
            Agent(
                id=r[0],
                archetype=r[1],
                nationality=r[2],
                income_tier=r[3],
                emirate=r[4],
                residency=r[5],
                language_profile=LanguageProfile.model_validate_json(r[6]),
                narrative=r[7] or "",
                behavioral_notes=r[8] or "",
                created_at=r[9],
            )
        )
    return agents


async def main_async(stimulus: str, n: int, seed: int | None) -> int:
    await init_db()
    kb = load_knowledge()
    agents = await _load_random_agents(n, seed)

    print(
        f"Stimulus: {stimulus!r}\nAgents: {len(agents)}  "
        f"(use_real_llm={settings.use_real_llm})\n",
        file=sys.stderr,
    )

    results = await asyncio.gather(
        *(get_agent_reaction(a, stimulus, world_state=None, kb=kb) for a in agents)
    )

    total_cost = 0.0
    sentiments: list[float] = []
    actions: list[float] = []
    for agent, (reaction, resp) in zip(agents, results):
        total_cost += resp.cost_usd
        sentiments.append(reaction.sentiment_score)
        actions.append(reaction.action_likelihood)
        print("=" * 78)
        print(
            f"agent={agent.id[:8]} {agent.nationality.value} | {agent.emirate.value} | "
            f"{agent.income_tier.value} | {agent.archetype.value} | "
            f"primary={agent.language_profile.primary.value}"
        )
        print(
            f"sentiment={reaction.sentiment_score:+.2f}  "
            f"action_likelihood={reaction.action_likelihood:.2f}  "
            f"tags={reaction.segment_tags}"
        )
        print(f"cost_usd={resp.cost_usd:.6f}  mock={resp.mock}")
        print()
        print(reaction.reaction_text)
    print("=" * 78)

    summary = {
        "n": len(agents),
        "total_cost_usd": round(total_cost, 6),
        "sentiment": {
            "min": round(min(sentiments), 2),
            "max": round(max(sentiments), 2),
            "mean": round(sum(sentiments) / len(sentiments), 2),
        },
        "action_likelihood": {
            "min": round(min(actions), 2),
            "max": round(max(actions), 2),
            "mean": round(sum(actions) / len(actions), 2),
        },
    }
    print(json.dumps(summary, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run N agents against one stimulus.")
    parser.add_argument("--stimulus", required=True, help="Marketing stimulus text")
    parser.add_argument("--n", type=int, default=5, help="Number of agents to sample (default 5)")
    parser.add_argument("--seed", type=int, default=None, help="RNG seed for agent selection")
    args = parser.parse_args()
    return asyncio.run(main_async(stimulus=args.stimulus, n=args.n, seed=args.seed))


if __name__ == "__main__":
    raise SystemExit(main())

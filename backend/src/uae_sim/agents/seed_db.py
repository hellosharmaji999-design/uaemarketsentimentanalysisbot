"""Seed the agents table.

Usage:
    uv run python -m uae_sim.agents.seed_db --n 200
    uv run python -m uae_sim.agents.seed_db --n 200 --force   # overwrite existing
    uv run python -m uae_sim.agents.seed_db --n 50 --seed 42  # reproducible
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import datetime, timezone

from ..communities import get_default_community
from ..config import settings
from ..db import get_connection, init_db
from ..knowledge import load_knowledge
from ..models import Agent
from .persona import render_persona
from .sampler import distribution_summary, sample_agents


async def _agent_count() -> int:
    async with get_connection() as db:
        async with db.execute("SELECT COUNT(*) FROM agents") as cur:
            row = await cur.fetchone()
    return int(row[0]) if row else 0


async def _wipe_agents() -> None:
    async with get_connection() as db:
        await db.execute("DELETE FROM agents")
        await db.commit()


async def _insert_agent(agent: Agent, narrative: str, community_id: str) -> None:
    async with get_connection() as db:
        await db.execute(
            """
            INSERT INTO agents
                (id, archetype, nationality, income_tier, emirate, residency,
                 language_profile_json, narrative, behavioral_notes, community_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                agent.id,
                agent.archetype.value,
                agent.nationality.value,
                agent.income_tier.value,
                agent.emirate.value,
                agent.residency.value,
                agent.language_profile.model_dump_json(),
                narrative,
                agent.behavioral_notes,
                community_id,
                agent.created_at.isoformat(),
            ),
        )
        await db.commit()


async def _render_with_progress(agents: list[Agent], kb) -> tuple[list[str], float]:
    """Render personas concurrently (semaphore lives in LLMClient).

    Returns (narratives in same order as agents, total_cost_usd).
    """
    total_cost = 0.0
    narratives: list[str] = [""] * len(agents)
    completed = 0
    lock = asyncio.Lock()

    async def _one(i: int, a: Agent) -> None:
        nonlocal total_cost, completed
        resp = await render_persona(a, kb)
        async with lock:
            narratives[i] = resp.text
            total_cost += resp.cost_usd
            completed += 1
            if completed % 20 == 0 or completed == len(agents):
                print(
                    f"  rendered {completed}/{len(agents)} (running cost ~${total_cost:.4f})",
                    file=sys.stderr,
                    flush=True,
                )

    await asyncio.gather(*(_one(i, a) for i, a in enumerate(agents)))
    return narratives, total_cost


async def main_async(n: int, seed: int | None, force: bool) -> int:
    await init_db()

    existing = await _agent_count()
    if existing > 0 and not force:
        print(
            f"Refusing to overwrite: agents table already has {existing} rows. "
            f"Re-run with --force to wipe and reseed.",
            file=sys.stderr,
        )
        return 2
    if existing > 0 and force:
        print(f"--force: deleting {existing} existing agents", file=sys.stderr)
        await _wipe_agents()

    kb = load_knowledge()
    print(f"Sampling {n} agents (seed={seed}, use_real_llm={settings.use_real_llm})...", file=sys.stderr)
    agents = sample_agents(n=n, seed=seed, kb=kb)

    print("Rendering personas...", file=sys.stderr)
    t0 = datetime.now(timezone.utc)
    narratives, total_cost = await _render_with_progress(agents, kb)
    dt = (datetime.now(timezone.utc) - t0).total_seconds()
    print(f"Done in {dt:.1f}s, total cost ~${total_cost:.4f}", file=sys.stderr)

    print("Inserting into DB...", file=sys.stderr)
    default_community = await get_default_community()
    for a, narrative in zip(agents, narratives):
        a.narrative = narrative
        await _insert_agent(a, narrative, community_id=default_community.id)

    summary = distribution_summary(agents)
    print(json.dumps({"count": len(agents), "cost_usd": total_cost, "distribution": summary}, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed the agents table.")
    parser.add_argument("--n", type=int, default=200, help="Number of agents to sample (default 200)")
    parser.add_argument("--seed", type=int, default=None, help="RNG seed for reproducible sampling")
    parser.add_argument("--force", action="store_true", help="Wipe existing agents before reseeding")
    args = parser.parse_args()
    return asyncio.run(main_async(n=args.n, seed=args.seed, force=args.force))


if __name__ == "__main__":
    raise SystemExit(main())

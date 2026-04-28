"""Minimal pipeline runner.

Currently supports running Stage 2 (adversarial gauntlet) in isolation. Later
steps will extend this to chain Stages 1-5.

Each invocation creates a `runs` row, writes one or more `run_events` rows,
and finalises the run row with status + total cost.

CLI:
    uv run python -m uae_sim.pipeline.runner --stage 2 \\
        --idea "Share your pet photo with #InsuredAndLoved to win a Mercedes."
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import datetime, timezone
from uuid import uuid4

from ..db import get_connection, init_db
from ..knowledge import load_knowledge
from ..knowledge.world_state import fetch_world_state
from ..models import (
    Agent,
    Brief,
    LanguageProfile,
    RunMode,
    RunStatus,
)
from .stage2_adversarial import run_adversarial


# --- DB helpers ---------------------------------------------------------------


async def _load_all_agents() -> list[Agent]:
    async with get_connection() as db:
        async with db.execute(
            "SELECT id, archetype, nationality, income_tier, emirate, residency, "
            "language_profile_json, narrative, behavioral_notes, created_at FROM agents"
        ) as cur:
            rows = await cur.fetchall()
    agents: list[Agent] = []
    for r in rows:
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


async def _create_run(brief: Brief) -> str:
    run_id = uuid4().hex
    now = datetime.now(timezone.utc).isoformat()
    async with get_connection() as db:
        await db.execute(
            "INSERT INTO runs (id, brief_json, status, validation_status, created_at, total_cost_usd) "
            "VALUES (?, ?, ?, ?, ?, 0.0)",
            (run_id, brief.model_dump_json(), RunStatus.running.value, "unverified", now),
        )
        await db.commit()
    return run_id


async def _log_event(run_id: str, stage: str, event_type: str, payload: dict) -> None:
    now = datetime.now(timezone.utc).isoformat()
    async with get_connection() as db:
        await db.execute(
            "INSERT INTO run_events (run_id, stage, event_type, payload_json, ts) VALUES (?, ?, ?, ?, ?)",
            (run_id, stage, event_type, json.dumps(payload, ensure_ascii=False), now),
        )
        await db.commit()


async def _complete_run(run_id: str, status: RunStatus, total_cost: float) -> None:
    now = datetime.now(timezone.utc).isoformat()
    async with get_connection() as db:
        await db.execute(
            "UPDATE runs SET status = ?, completed_at = ?, total_cost_usd = ? WHERE id = ?",
            (status.value, now, total_cost, run_id),
        )
        await db.commit()


# --- stage 2 driver -----------------------------------------------------------


async def run_stage2(idea: str) -> int:
    await init_db()
    agents = await _load_all_agents()
    if not agents:
        print(
            "No agents in DB. Run: uv run python -m uae_sim.agents.seed_db --n 200",
            file=sys.stderr,
        )
        return 2

    brief = Brief(mode=RunMode.reaction, campaign_text=idea)
    run_id = await _create_run(brief)
    print(f"run_id={run_id}", file=sys.stderr)

    kb = load_knowledge()
    world_state = await fetch_world_state(brief)

    await _log_event(
        run_id,
        stage="stage2_adversarial",
        event_type="stage_started",
        payload={"idea": idea, "agent_pool_size": len(agents)},
    )

    t0 = datetime.now(timezone.utc)
    try:
        aggregated, details, total_cost = await run_adversarial(
            idea=idea, kb=kb, agents=agents, world_state=world_state, max_critics=10
        )
    except Exception as exc:  # noqa: BLE001
        await _log_event(
            run_id,
            stage="stage2_adversarial",
            event_type="stage_failed",
            payload={"error": f"{type(exc).__name__}: {exc}"},
        )
        await _complete_run(run_id, RunStatus.failed, 0.0)
        raise

    dt = (datetime.now(timezone.utc) - t0).total_seconds()

    for d in details:
        await _log_event(
            run_id,
            stage="stage2_adversarial",
            event_type="critic_response",
            payload=d,
        )

    summary_payload = {
        "idea_id": aggregated.idea_id,
        "survival_count": aggregated.survival_count,
        "total_critics": aggregated.total_critics,
        "objections": aggregated.objections,
        "cultural_flags": aggregated.cultural_flags,
        "duration_s": dt,
        "total_cost_usd": total_cost,
    }
    await _log_event(
        run_id,
        stage="stage2_adversarial",
        event_type="stage_complete",
        payload=summary_payload,
    )
    await _complete_run(run_id, RunStatus.complete, total_cost)

    print("=" * 78)
    print(f"Stage 2 — Adversarial gauntlet")
    print(f"Idea: {idea}")
    print(
        f"Survival: {aggregated.survival_count}/{aggregated.total_critics} critics "
        f"would let this idea survive contact."
    )
    print(f"Duration: {dt:.1f}s   Total cost: ${total_cost:.4f}")
    print()
    print("Per-critic verdicts:")
    for d in details:
        print(
            f"  [{d['nationality']}/{d['emirate']}/{d['income_tier']}/{d['archetype']}/"
            f"{d['primary_language']}] survive={d['would_survive']}"
        )
        for o in d["objections"]:
            print(f"     - {o}")
        if d["cultural_flags"]:
            print(f"     flags: {d['cultural_flags']}")
    print()
    print("Aggregated cultural flags (top):")
    flag_counts: dict[str, int] = {}
    for f in aggregated.cultural_flags:
        flag_counts[f] = flag_counts.get(f, 0) + 1
    for flag, n in sorted(flag_counts.items(), key=lambda kv: -kv[1])[:10]:
        print(f"  {n:>2}x  {flag}")
    print("=" * 78)
    return 0


# --- CLI ----------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a single pipeline stage in isolation.")
    parser.add_argument("--stage", type=int, required=True, choices=[2], help="Stage number")
    parser.add_argument("--idea", type=str, help="Campaign idea text (Stage 2)")
    args = parser.parse_args()

    if args.stage == 2:
        if not args.idea:
            parser.error("--idea is required for --stage 2")
        return asyncio.run(run_stage2(args.idea))
    parser.error(f"Stage {args.stage} not yet implemented")
    return 2  # unreachable


if __name__ == "__main__":
    raise SystemExit(main())

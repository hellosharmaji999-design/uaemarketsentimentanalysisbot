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
from .stage3_stakes import STAKE_TYPES, run_stakes
from .stage4_equilibrium import run_equilibrium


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


# --- stage 3 driver -----------------------------------------------------------


async def run_stage3(ideas_file: str, sample_size: int, seed: int | None) -> int:
    import yaml

    await init_db()
    agents = await _load_all_agents()
    if not agents:
        print(
            "No agents in DB. Run: uv run python -m uae_sim.agents.seed_db --n 200",
            file=sys.stderr,
        )
        return 2

    with open(ideas_file, "r", encoding="utf-8") as f:
        doc = yaml.safe_load(f)
    raw_ideas = doc.get("ideas") if isinstance(doc, dict) else doc
    if not raw_ideas:
        print(f"No ideas in {ideas_file}", file=sys.stderr)
        return 2

    brief = Brief(
        mode=RunMode.generate,
        goal_text=f"Stage 3 stakes test against {len(raw_ideas)} ideas from {ideas_file}",
    )
    run_id = await _create_run(brief)
    print(f"run_id={run_id}", file=sys.stderr)

    kb = load_knowledge()
    world_state = await fetch_world_state(brief)

    await _log_event(
        run_id,
        stage="stage3_stakes",
        event_type="stage_started",
        payload={"ideas_file": ideas_file, "n_ideas": len(raw_ideas), "sample_size": sample_size},
    )

    t0 = datetime.now(timezone.utc)
    try:
        result, detail, total_cost = await run_stakes(
            ideas=raw_ideas,
            kb=kb,
            agents=agents,
            world_state=world_state,
            sample_size=sample_size,
            seed=seed,
        )
    except Exception as exc:  # noqa: BLE001
        await _log_event(
            run_id,
            stage="stage3_stakes",
            event_type="stage_failed",
            payload={"error": f"{type(exc).__name__}: {exc}"},
        )
        await _complete_run(run_id, RunStatus.failed, 0.0)
        raise

    dt = (datetime.now(timezone.utc) - t0).total_seconds()

    await _log_event(
        run_id,
        stage="stage3_stakes",
        event_type="stage_complete",
        payload={
            "rankings": result.idea_rankings,
            "n_sampled": detail["n_sampled"],
            "n_money_voters": detail["n_money_voters"],
            "n_social_voters": detail["n_social_voters"],
            "by_nationality": detail["by_nationality"],
            "by_archetype": detail["by_archetype"],
            "by_income": detail["by_income"],
            "duration_s": dt,
            "total_cost_usd": total_cost,
        },
    )
    await _complete_run(run_id, RunStatus.complete, total_cost)

    # Pretty print
    ideas = detail["ideas"]
    id_to_text = {i["id"]: i["text"] for i in ideas}
    print("=" * 78)
    print("Stage 3 — Stakes test")
    print(f"Sampled {detail['n_sampled']} agents · duration {dt:.1f}s · cost ${total_cost:.4f}")
    print(
        f"money_pick voters: {detail['n_money_voters']}/{detail['n_sampled']}   "
        f"social voters: {detail['n_social_voters']}/{detail['n_sampled']}"
    )
    print()
    print("Overall share-of-pick (per stake type)")
    print(f"  {'idea':<10}  {'attention':>9}  {'money':>9}  {'social':>9}  {'action':>9}   text")
    for idea in ideas:
        r = result.idea_rankings[idea["id"]]
        print(
            f"  {idea['id']:<10}  "
            f"{r['attention']:>9.2f}  {r['money']:>9.2f}  {r['social']:>9.2f}  {r['action']:>9.2f}   "
            f"{idea['text'][:50]}{'…' if len(idea['text']) > 50 else ''}"
        )

    def _seg_table(title: str, table: dict[str, dict]) -> None:
        print()
        print(f"By {title} — attention / action winners per segment")
        for seg in sorted(table.keys()):
            seg_row = table[seg]
            top_attn = max(seg_row["attention"].items(), key=lambda kv: kv[1], default=("-", 0))
            top_act = max(seg_row["action"].items(), key=lambda kv: kv[1], default=("-", 0))
            print(
                f"  {seg:<28}  attention -> {top_attn[0]} ({top_attn[1]:.2f})   "
                f"action -> {top_act[0]} ({top_act[1]:.2f})"
            )

    _seg_table("nationality", detail["by_nationality"])
    _seg_table("archetype", detail["by_archetype"])
    _seg_table("income", detail["by_income"])
    print("=" * 78)
    return 0


# --- stage 4 driver -----------------------------------------------------------


async def run_stage4(ideas_file: str, top_n: int, rounds: int, network_size: int, seed: int | None) -> int:
    import yaml

    await init_db()
    agents = await _load_all_agents()
    if not agents:
        print(
            "No agents in DB. Run: uv run python -m uae_sim.agents.seed_db --n 200",
            file=sys.stderr,
        )
        return 2

    with open(ideas_file, "r", encoding="utf-8") as f:
        doc = yaml.safe_load(f)
    raw_ideas = doc.get("ideas") if isinstance(doc, dict) else doc
    if not raw_ideas:
        print(f"No ideas in {ideas_file}", file=sys.stderr)
        return 2
    raw_ideas = raw_ideas[:top_n]

    brief = Brief(
        mode=RunMode.generate,
        goal_text=f"Stage 4 equilibrium against {len(raw_ideas)} ideas, {rounds} rounds, n={network_size}",
    )
    run_id = await _create_run(brief)
    print(f"run_id={run_id}", file=sys.stderr)

    kb = load_knowledge()
    world_state = await fetch_world_state(brief)

    await _log_event(
        run_id,
        stage="stage4_equilibrium",
        event_type="stage_started",
        payload={
            "n_ideas": len(raw_ideas),
            "rounds": rounds,
            "network_size": network_size,
        },
    )

    t0 = datetime.now(timezone.utc)
    try:
        result, details, total_cost = await run_equilibrium(
            ideas=raw_ideas,
            kb=kb,
            agents=agents,
            world_state=world_state,
            rounds=rounds,
            network_size=network_size,
            seed=seed,
        )
    except Exception as exc:  # noqa: BLE001
        await _log_event(
            run_id,
            stage="stage4_equilibrium",
            event_type="stage_failed",
            payload={"error": f"{type(exc).__name__}: {exc}"},
        )
        await _complete_run(run_id, RunStatus.failed, 0.0)
        raise

    dt = (datetime.now(timezone.utc) - t0).total_seconds()

    await _log_event(
        run_id,
        stage="stage4_equilibrium",
        event_type="stage_complete",
        payload={
            "trajectories": result.idea_trajectories,
            "details": [
                {k: v for k, v in d.items() if k != "agent_trajectories"}
                for d in details
            ],
            "duration_s": dt,
            "total_cost_usd": total_cost,
        },
    )
    await _complete_run(run_id, RunStatus.complete, total_cost)

    print("=" * 78)
    print("Stage 4 — Equilibrium simulation")
    print(
        f"{len(raw_ideas)} ideas × n={network_size} × {rounds} rounds   "
        f"duration {dt:.1f}s   cost ${total_cost:.4f}"
    )
    for d in details:
        idea = d["idea"]
        print()
        print(f"  {idea['id']} :: {idea['text'][:70]}")
        print(
            f"    network: {d['network']['nodes']} nodes, {d['network']['edges']} edges, "
            f"mean_deg={d['network']['mean_degree']}, components={d['network']['components']}"
        )
        print(
            f"    {'round':>5}  {'mean':>6}  {'std':>6}  {'min':>6}  {'max':>6}  {'action':>6}"
        )
        for s in d["summaries"]:
            print(
                f"    {s['round']:>5}  "
                f"{s['mean_sentiment']:>+6.2f}  {s['std_sentiment']:>6.3f}  "
                f"{s['min_sentiment']:>+6.2f}  {s['max_sentiment']:>+6.2f}  "
                f"{s['mean_action_likelihood']:>6.2f}"
            )
        print(
            f"    amplifiers={d['amplifiers']}  killers={d['killers']}  "
            f"flips_to_+={d['flips_to_positive']}  flips_to_-={d['flips_to_negative']}"
        )
        print(f"    verdict: {d['verdict']}")
        print("    delta sentiment by nationality:")
        for k, v in sorted(d["nationality_delta_mean"].items(), key=lambda kv: -kv[1]):
            print(f"      {k:<28}  {v:+.2f}")
    print("=" * 78)
    return 0


# --- CLI ----------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a single pipeline stage in isolation.")
    parser.add_argument("--stage", type=int, required=True, choices=[2, 3, 4], help="Stage number")
    parser.add_argument("--idea", type=str, help="Campaign idea text (Stage 2)")
    parser.add_argument("--ideas-file", type=str, help="YAML file with idea list (Stage 3 / 4)")
    parser.add_argument("--sample-size", type=int, default=100, help="Stage 3 sample size")
    parser.add_argument("--top-n", type=int, default=3, help="Stage 4: take first N ideas from file")
    parser.add_argument("--rounds", type=int, default=4, help="Stage 4 rounds")
    parser.add_argument("--network-size", type=int, default=50, help="Stage 4 network size")
    parser.add_argument("--seed", type=int, default=None, help="RNG seed for sampling/network")
    args = parser.parse_args()

    if args.stage == 2:
        if not args.idea:
            parser.error("--idea is required for --stage 2")
        return asyncio.run(run_stage2(args.idea))
    if args.stage == 3:
        if not args.ideas_file:
            parser.error("--ideas-file is required for --stage 3")
        return asyncio.run(run_stage3(args.ideas_file, args.sample_size, args.seed))
    if args.stage == 4:
        if not args.ideas_file:
            parser.error("--ideas-file is required for --stage 4")
        return asyncio.run(
            run_stage4(args.ideas_file, args.top_n, args.rounds, args.network_size, args.seed)
        )
    parser.error(f"Stage {args.stage} not yet implemented")
    return 2  # unreachable


if __name__ == "__main__":
    raise SystemExit(main())

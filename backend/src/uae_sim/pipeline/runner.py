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

from ..agents.sampler import sample_agents_for_community
from ..communities import get_community, get_default_community
from ..config import settings
from ..db import get_connection, init_db
from ..knowledge import load_knowledge
from ..knowledge.world_state import fetch_world_state
from ..models import (
    Agent,
    Brief,
    Community,
    LanguageProfile,
    RunMode,
    RunStatus,
)
from .stage2_adversarial import run_adversarial
from .stage3_stakes import STAKE_TYPES, run_stakes
from .stage4_equilibrium import run_equilibrium
from .stage1_generate import run_generate, select_diverse
from .stage5_synthesis import (
    run_synthesis,
    save_report_markdown,
    stage2_payload_from_run,
)


# --- DB helpers ---------------------------------------------------------------


async def _load_all_agents(community_id: str | None = None) -> list[Agent]:
    """Load persisted agents from the DB, optionally filtered by community.

    The default community owns the 200 seeded agents. Non-default communities
    don't pre-materialize their populations — see ``resolve_run_population``
    for the run-time sampling path.
    """
    sql = (
        "SELECT id, archetype, nationality, income_tier, emirate, residency, "
        "language_profile_json, narrative, behavioral_notes, created_at FROM agents"
    )
    params: tuple = ()
    if community_id is not None:
        sql += " WHERE community_id = ?"
        params = (community_id,)
    async with get_connection() as db:
        async with db.execute(sql, params) as cur:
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


async def resolve_community(community_id: str | None) -> Community:
    """Look up the requested community or fall back to the default."""
    if community_id:
        c = await get_community(community_id)
        if c is None:
            raise ValueError(f"community not found: {community_id}")
        return c
    return await get_default_community()


async def resolve_run_population(community: Community, seed: int | None = None) -> list[Agent]:
    """Return the agent pool a run should use against ``community``.

    - Default community: load the persisted 200 from the DB (preserves
      narratives, ids, and prior reactions).
    - Custom community: sample a fresh in-memory population matching the
      filters. Narratives stay empty in this case — agents are transient.
    """
    if community.is_default:
        agents = await _load_all_agents(community_id=community.id)
        if agents:
            return agents
        # Default community exists but is empty — fall through to fresh sample.
    return sample_agents_for_community(community, seed=seed)


async def _create_run(brief: Brief, community_id: str) -> str:
    run_id = uuid4().hex
    now = datetime.now(timezone.utc).isoformat()
    async with get_connection() as db:
        await db.execute(
            "INSERT INTO runs (id, brief_json, status, validation_status, community_id, "
            "created_at, total_cost_usd) "
            "VALUES (?, ?, ?, ?, ?, ?, 0.0)",
            (
                run_id,
                brief.model_dump_json(),
                RunStatus.running.value,
                "unverified",
                community_id,
                now,
            ),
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


async def run_stage2(idea: str, community_id: str | None = None) -> int:
    await init_db()
    community = await resolve_community(community_id)
    agents = await resolve_run_population(community)
    if not agents:
        print(
            "No agents available. For the default community, run:\n"
            "  uv run python -m uae_sim.agents.seed_db --n 200",
            file=sys.stderr,
        )
        return 2

    brief = Brief(mode=RunMode.reaction, campaign_text=idea, community_id=community.id)
    run_id = await _create_run(brief, community_id=community.id)
    print(f"run_id={run_id}  community={community.name} (n={len(agents)})", file=sys.stderr)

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


async def run_stage3(ideas_file: str, sample_size: int, seed: int | None, community_id: str | None = None) -> int:
    import yaml

    await init_db()
    community = await resolve_community(community_id)
    agents = await resolve_run_population(community, seed=seed)
    if not agents:
        print(
            "No agents available. For the default community, run:\n"
            "  uv run python -m uae_sim.agents.seed_db --n 200",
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
        community_id=community.id,
    )
    run_id = await _create_run(brief, community_id=community.id)
    print(f"run_id={run_id}  community={community.name} (n={len(agents)})", file=sys.stderr)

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


async def run_stage4(ideas_file: str, top_n: int, rounds: int, network_size: int, seed: int | None, community_id: str | None = None) -> int:
    import yaml

    await init_db()
    community = await resolve_community(community_id)
    agents = await resolve_run_population(community, seed=seed)
    if not agents:
        print(
            "No agents available. For the default community, run:\n"
            "  uv run python -m uae_sim.agents.seed_db --n 200",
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
        community_id=community.id,
    )
    run_id = await _create_run(brief, community_id=community.id)
    print(f"run_id={run_id}  community={community.name} (n={len(agents)})", file=sys.stderr)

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


# --- full pipeline driver -----------------------------------------------------


async def run_full(
    brief_file: str,
    sample_size: int,
    rounds: int,
    network_size: int,
    seed: int | None,
    community_id: str | None = None,
) -> int:
    """Reaction-mode end-to-end: load brief.yaml, run stages 2->3->4->5."""
    import yaml

    await init_db()

    with open(brief_file, "r", encoding="utf-8") as f:
        doc = yaml.safe_load(f)

    mode = doc.get("mode", "reaction")
    top_n = int(doc.get("top_n", 6))
    # community_id from CLI overrides brief.yaml; brief.yaml may also set it
    requested_community = community_id or doc.get("community_id")
    community = await resolve_community(requested_community)
    agents = await resolve_run_population(community, seed=seed)
    if not agents:
        print(
            "No agents available. For the default community, run:\n"
            "  uv run python -m uae_sim.agents.seed_db --n 200",
            file=sys.stderr,
        )
        return 2
    print(
        f"Community: {community.name} (id={community.id}) — n={len(agents)}",
        file=sys.stderr,
    )

    if mode == "reaction":
        campaign_text = doc.get("campaign_text")
        if not campaign_text:
            print("brief.yaml must include campaign_text for reaction mode", file=sys.stderr)
            return 2
        alternatives = doc.get("alternatives") or []
        ideas: list[dict] = [{"id": "idea_a", "text": campaign_text}]
        for i, alt in enumerate(alternatives, start=2):
            if isinstance(alt, str):
                ideas.append({"id": f"idea_{chr(96 + i)}", "text": alt})
            else:
                ideas.append(
                    {"id": str(alt.get("id") or f"idea_{chr(96 + i)}"), "text": str(alt["text"])}
                )
        brief = Brief(
            mode=RunMode.reaction,
            campaign_text=campaign_text,
            brand_context=doc.get("brand_context"),
            target_segments=doc.get("target_segments"),
            community_id=community.id,
        )
        generated_pool: list[dict] = []
    elif mode == "generate":
        goal_text = doc.get("goal_text")
        if not goal_text:
            print("brief.yaml must include goal_text for generate mode", file=sys.stderr)
            return 2
        brief = Brief(
            mode=RunMode.generate,
            goal_text=goal_text,
            brand_context=doc.get("brand_context"),
            target_segments=doc.get("target_segments"),
            community_id=community.id,
        )
        ideas = []  # filled by Stage 1 below
        generated_pool = []
    else:
        print(f"unknown mode: {mode!r}", file=sys.stderr)
        return 2
    run_id = await _create_run(brief, community_id=community.id)
    print(f"run_id={run_id}", file=sys.stderr)

    kb = load_knowledge()
    world_state = await fetch_world_state(brief)

    await _log_event(
        run_id,
        stage="full",
        event_type="pipeline_started",
        payload={"n_ideas": len(ideas), "sample_size": sample_size, "rounds": rounds},
    )

    total_cost = 0.0

    # Stage 1 — only in generate mode
    if mode == "generate":
        print("Running Stage 1 (idea generator)...", file=sys.stderr)
        typed, generated_pool, gen_resp = await run_generate(brief, kb, world_state)
        total_cost += gen_resp.cost_usd
        await _log_event(
            run_id,
            stage="stage1_generate",
            event_type="stage_complete",
            payload={
                "n_generated": len(generated_pool),
                "ideas": generated_pool,
                "cost_usd": gen_resp.cost_usd,
            },
        )
        # Pick a diverse subset to feed into stages 2-5.
        selected = select_diverse(generated_pool, n=top_n)
        ideas = [{"id": s["id"], "text": s["text"]} for s in selected]
        print(
            f"  generated {len(generated_pool)} ideas, picked {len(ideas)} for downstream",
            file=sys.stderr,
        )

    # Stage 2 — once per idea
    print("Running Stage 2 (adversarial gauntlet) per idea...", file=sys.stderr)
    s2_payload: dict[str, dict] = {}
    for idea in ideas:
        aggregated, details, cost = await run_adversarial(
            idea=idea["text"], kb=kb, agents=agents, world_state=world_state, max_critics=10
        )
        total_cost += cost
        s2_payload[idea["id"]] = stage2_payload_from_run(aggregated, details)
        await _log_event(
            run_id,
            stage="stage2_adversarial",
            event_type="critic_response",
            payload={"idea_id": idea["id"], "details": details},
        )
        await _log_event(
            run_id,
            stage="stage2_adversarial",
            event_type="stage_complete",
            payload={"idea_id": idea["id"], **s2_payload[idea["id"]], "cost_usd": cost},
        )

    # Stage 3 — once for the full idea list
    print("Running Stage 3 (stakes)...", file=sys.stderr)
    s3_result, s3_detail, s3_cost = await run_stakes(
        ideas=ideas,
        kb=kb,
        agents=agents,
        world_state=world_state,
        sample_size=sample_size,
        seed=seed,
    )
    total_cost += s3_cost
    s3_payload = {
        "ideas": s3_detail["ideas"],
        "rankings": s3_result.idea_rankings,
        "by_nationality": s3_detail["by_nationality"],
        "by_archetype": s3_detail["by_archetype"],
    }
    await _log_event(
        run_id,
        stage="stage3_stakes",
        event_type="stage_complete",
        payload={**s3_payload, "cost_usd": s3_cost},
    )

    # Stage 4 — for each idea
    print("Running Stage 4 (equilibrium)...", file=sys.stderr)
    s4_eq_result, s4_details, s4_cost = await run_equilibrium(
        ideas=ideas,
        kb=kb,
        agents=agents,
        world_state=world_state,
        rounds=rounds,
        network_size=network_size,
        seed=seed,
    )
    total_cost += s4_cost
    s4_payload = [
        {k: v for k, v in d.items() if k != "agent_trajectories"} for d in s4_details
    ]
    await _log_event(
        run_id,
        stage="stage4_equilibrium",
        event_type="stage_complete",
        payload={"trajectories": s4_eq_result.idea_trajectories, "details": s4_payload, "cost_usd": s4_cost},
    )

    # Stage 5 — synthesis
    print("Running Stage 5 (synthesis)...", file=sys.stderr)
    report, syn_resp = await run_synthesis(
        brief=brief,
        ideas=ideas,
        stage2=s2_payload,
        stage3=s3_payload,
        stage4=s4_payload,
        world_state=world_state,
        kb=kb,
    )
    total_cost += syn_resp.cost_usd

    md_path = save_report_markdown(run_id, report, settings.data_dir)
    await _log_event(
        run_id,
        stage="stage5_synthesis",
        event_type="stage_complete",
        payload={
            "ranked_ideas": report.ranked_ideas,
            "segment_heatmap": report.segment_heatmap,
            "key_insights": report.key_insights,
            "confidence": report.confidence,
            "watch_outs": report.watch_outs,
            "markdown_path": str(md_path),
            "cost_usd": syn_resp.cost_usd,
        },
    )
    await _complete_run(run_id, RunStatus.complete, total_cost)

    print("=" * 78)
    print(f"Full pipeline complete   total cost ${total_cost:.4f}")
    print(f"Markdown report: {md_path}")
    print("=" * 78)
    print(report.markdown_report)
    return 0


# --- CLI ----------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a single pipeline stage in isolation.")
    parser.add_argument("--stage", type=int, choices=[2, 3, 4], help="Stage number (single-stage mode)")
    parser.add_argument("--full", action="store_true", help="Run stages 2->5 end-to-end against a brief")
    parser.add_argument("--brief-file", type=str, help="YAML brief (used with --full)")
    parser.add_argument("--idea", type=str, help="Campaign idea text (Stage 2)")
    parser.add_argument("--ideas-file", type=str, help="YAML file with idea list (Stage 3 / 4)")
    parser.add_argument("--sample-size", type=int, default=100, help="Stage 3 sample size")
    parser.add_argument("--top-n", type=int, default=3, help="Stage 4: take first N ideas from file")
    parser.add_argument("--rounds", type=int, default=4, help="Stage 4 rounds")
    parser.add_argument("--network-size", type=int, default=50, help="Stage 4 network size")
    parser.add_argument("--seed", type=int, default=None, help="RNG seed for sampling/network")
    parser.add_argument("--community-id", type=str, default=None, help="Run against this community (default if omitted)")
    args = parser.parse_args()

    if args.full:
        if not args.brief_file:
            parser.error("--brief-file is required with --full")
        return asyncio.run(
            run_full(args.brief_file, args.sample_size, args.rounds, args.network_size, args.seed, args.community_id)
        )
    if args.stage is None:
        parser.error("--stage or --full is required")
    if args.stage == 2:
        if not args.idea:
            parser.error("--idea is required for --stage 2")
        return asyncio.run(run_stage2(args.idea, args.community_id))
    if args.stage == 3:
        if not args.ideas_file:
            parser.error("--ideas-file is required for --stage 3")
        return asyncio.run(run_stage3(args.ideas_file, args.sample_size, args.seed, args.community_id))
    if args.stage == 4:
        if not args.ideas_file:
            parser.error("--ideas-file is required for --stage 4")
        return asyncio.run(
            run_stage4(args.ideas_file, args.top_n, args.rounds, args.network_size, args.seed, args.community_id)
        )
    parser.error(f"Stage {args.stage} not yet implemented")
    return 2  # unreachable


if __name__ == "__main__":
    raise SystemExit(main())

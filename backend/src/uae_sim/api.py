"""Minimal FastAPI surface so the frontend can drive the engine.

This is a thin slice â€” not the full Step 10 API. It exposes only what the
single-page UI in `frontend/src/app/page.tsx` needs:
- agent population summary (sanity that the synthetic pool is healthy)
- POST a campaign idea, run Stage 2 (adversarial gauntlet) end-to-end
- list recent runs and pull the event log for one run

Mock-LLM stays the default (settings.use_real_llm=False); no Anthropic API
calls happen unless the user flips USE_REAL_LLM in .env.
"""
from __future__ import annotations

import asyncio
import json
import logging
from collections import Counter
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from .config import settings
from .db import get_connection, init_db
from .knowledge import load_knowledge
from .knowledge.world_state import fetch_world_state
from .models import Agent, Brief, LanguageProfile, RunMode, RunStatus
from .pipeline.stage2_adversarial import run_adversarial
from .pipeline.stage3_stakes import STAKE_TYPES, run_stakes
from .pipeline.stage4_equilibrium import run_equilibrium
from .pipeline.stage1_generate import run_generate, select_diverse
from .pipeline.stage5_synthesis import (
    run_synthesis,
    save_report_markdown,
    stage2_payload_from_run,
)


app = FastAPI(title="UAE Insurance Marketing Simulator", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def _startup() -> None:
    await init_db()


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


# --- response models ----------------------------------------------------------


class AgentSummary(BaseModel):
    total: int
    by_nationality: dict[str, int]
    by_archetype: dict[str, int]
    by_emirate: dict[str, int]
    by_income: dict[str, int]
    by_primary_language: dict[str, int]
    use_real_llm: bool


class CriticDetail(BaseModel):
    agent_id: str
    nationality: str
    emirate: str
    income_tier: str
    archetype: str
    primary_language: str
    would_survive: bool
    objections: list[str]
    cultural_flags: list[str]
    cost_usd: float
    mock: bool


class Stage2Response(BaseModel):
    run_id: str
    idea: str
    survival_count: int
    total_critics: int
    objections: list[str]
    cultural_flags: list[str]
    flag_counts: dict[str, int]
    duration_s: float
    total_cost_usd: float
    use_real_llm: bool
    details: list[CriticDetail]


class Stage2Request(BaseModel):
    idea: str = Field(..., min_length=4, max_length=2000)


class RunListItem(BaseModel):
    id: str
    status: str
    validation_status: str
    created_at: str
    completed_at: str | None
    total_cost_usd: float
    idea: str | None


class RunEventOut(BaseModel):
    stage: str
    event_type: str
    payload: dict
    ts: str


class RunDetail(BaseModel):
    id: str
    brief: dict
    status: str
    validation_status: str
    created_at: str
    completed_at: str | None
    total_cost_usd: float
    events: list[RunEventOut]


# --- routes -------------------------------------------------------------------


@app.get("/api/health")
async def health() -> dict:
    return {"ok": True, "use_real_llm": settings.use_real_llm}


@app.get("/api/agents/summary", response_model=AgentSummary)
async def agents_summary() -> AgentSummary:
    agents = await _load_all_agents()
    return AgentSummary(
        total=len(agents),
        by_nationality=dict(Counter(a.nationality.value for a in agents)),
        by_archetype=dict(Counter(a.archetype.value for a in agents)),
        by_emirate=dict(Counter(a.emirate.value for a in agents)),
        by_income=dict(Counter(a.income_tier.value for a in agents)),
        by_primary_language=dict(Counter(a.language_profile.primary.value for a in agents)),
        use_real_llm=settings.use_real_llm,
    )


@app.post("/api/runs/stage2", response_model=Stage2Response)
async def post_stage2(req: Stage2Request) -> Stage2Response:
    agents = await _load_all_agents()
    if not agents:
        raise HTTPException(
            status_code=400,
            detail="No agents in DB. Run: uv run python -m uae_sim.agents.seed_db --n 200",
        )

    brief = Brief(mode=RunMode.reaction, campaign_text=req.idea)
    run_id = uuid4().hex
    now = datetime.now(timezone.utc).isoformat()
    async with get_connection() as db:
        await db.execute(
            "INSERT INTO runs (id, brief_json, status, validation_status, created_at, total_cost_usd) "
            "VALUES (?, ?, ?, ?, ?, 0.0)",
            (run_id, brief.model_dump_json(), RunStatus.running.value, "unverified", now),
        )
        await db.commit()

    kb = load_knowledge()
    world_state = await fetch_world_state(brief)

    async def _log(stage: str, event_type: str, payload: dict) -> None:
        ts = datetime.now(timezone.utc).isoformat()
        async with get_connection() as db:
            await db.execute(
                "INSERT INTO run_events (run_id, stage, event_type, payload_json, ts) "
                "VALUES (?, ?, ?, ?, ?)",
                (run_id, stage, event_type, json.dumps(payload, ensure_ascii=False), ts),
            )
            await db.commit()

    await _log("stage2_adversarial", "stage_started", {"idea": req.idea, "agent_pool_size": len(agents)})

    t0 = datetime.now(timezone.utc)
    try:
        aggregated, details, total_cost = await run_adversarial(
            idea=req.idea, kb=kb, agents=agents, world_state=world_state, max_critics=10
        )
    except Exception as exc:  # noqa: BLE001
        await _log("stage2_adversarial", "stage_failed", {"error": f"{type(exc).__name__}: {exc}"})
        async with get_connection() as db:
            await db.execute(
                "UPDATE runs SET status = ?, completed_at = ? WHERE id = ?",
                (RunStatus.failed.value, datetime.now(timezone.utc).isoformat(), run_id),
            )
            await db.commit()
        raise HTTPException(status_code=500, detail=str(exc))

    dt = (datetime.now(timezone.utc) - t0).total_seconds()
    for d in details:
        await _log("stage2_adversarial", "critic_response", d)

    flag_counts: dict[str, int] = dict(Counter(aggregated.cultural_flags))
    summary_payload = {
        "idea_id": aggregated.idea_id,
        "survival_count": aggregated.survival_count,
        "total_critics": aggregated.total_critics,
        "objections": aggregated.objections,
        "cultural_flags": aggregated.cultural_flags,
        "flag_counts": flag_counts,
        "duration_s": dt,
        "total_cost_usd": total_cost,
    }
    await _log("stage2_adversarial", "stage_complete", summary_payload)

    async with get_connection() as db:
        await db.execute(
            "UPDATE runs SET status = ?, completed_at = ?, total_cost_usd = ? WHERE id = ?",
            (RunStatus.complete.value, datetime.now(timezone.utc).isoformat(), total_cost, run_id),
        )
        await db.commit()

    return Stage2Response(
        run_id=run_id,
        idea=req.idea,
        survival_count=aggregated.survival_count,
        total_critics=aggregated.total_critics,
        objections=aggregated.objections,
        cultural_flags=aggregated.cultural_flags,
        flag_counts=flag_counts,
        duration_s=dt,
        total_cost_usd=total_cost,
        use_real_llm=settings.use_real_llm,
        details=[CriticDetail(**d) for d in details],
    )


class IdeaIn(BaseModel):
    id: str | None = None
    text: str = Field(..., min_length=4, max_length=500)


class Stage3Request(BaseModel):
    ideas: list[IdeaIn] = Field(..., min_length=1, max_length=7)
    sample_size: int = Field(100, ge=10, le=200)
    seed: int | None = None


class Stage3Response(BaseModel):
    run_id: str
    n_sampled: int
    n_money_voters: int
    n_social_voters: int
    duration_s: float
    total_cost_usd: float
    use_real_llm: bool
    ideas: list[dict]
    rankings: dict[str, dict[str, float]]
    by_nationality: dict[str, dict[str, dict[str, float]]]
    by_archetype: dict[str, dict[str, dict[str, float]]]
    by_income: dict[str, dict[str, dict[str, float]]]


@app.post("/api/runs/stage3", response_model=Stage3Response)
async def post_stage3(req: Stage3Request) -> Stage3Response:
    agents = await _load_all_agents()
    if not agents:
        raise HTTPException(
            status_code=400,
            detail="No agents in DB. Run: uv run python -m uae_sim.agents.seed_db --n 200",
        )

    ideas_payload = [
        {"id": idea.id or f"idea_{i + 1}", "text": idea.text} for i, idea in enumerate(req.ideas)
    ]
    brief = Brief(
        mode=RunMode.generate,
        goal_text=f"Stage 3 stakes test against {len(ideas_payload)} ideas",
    )
    run_id = uuid4().hex
    now = datetime.now(timezone.utc).isoformat()
    async with get_connection() as db:
        await db.execute(
            "INSERT INTO runs (id, brief_json, status, validation_status, created_at, total_cost_usd) "
            "VALUES (?, ?, ?, ?, ?, 0.0)",
            (run_id, brief.model_dump_json(), RunStatus.running.value, "unverified", now),
        )
        await db.commit()

    kb = load_knowledge()
    world_state = await fetch_world_state(brief)

    async def _log(stage: str, event_type: str, payload: dict) -> None:
        ts = datetime.now(timezone.utc).isoformat()
        async with get_connection() as db:
            await db.execute(
                "INSERT INTO run_events (run_id, stage, event_type, payload_json, ts) "
                "VALUES (?, ?, ?, ?, ?)",
                (run_id, stage, event_type, json.dumps(payload, ensure_ascii=False), ts),
            )
            await db.commit()

    await _log(
        "stage3_stakes",
        "stage_started",
        {"n_ideas": len(ideas_payload), "sample_size": req.sample_size},
    )

    t0 = datetime.now(timezone.utc)
    try:
        result, detail, total_cost = await run_stakes(
            ideas=ideas_payload,
            kb=kb,
            agents=agents,
            world_state=world_state,
            sample_size=req.sample_size,
            seed=req.seed,
        )
    except Exception as exc:  # noqa: BLE001
        await _log("stage3_stakes", "stage_failed", {"error": f"{type(exc).__name__}: {exc}"})
        async with get_connection() as db:
            await db.execute(
                "UPDATE runs SET status = ?, completed_at = ? WHERE id = ?",
                (RunStatus.failed.value, datetime.now(timezone.utc).isoformat(), run_id),
            )
            await db.commit()
        raise HTTPException(status_code=500, detail=str(exc))

    dt = (datetime.now(timezone.utc) - t0).total_seconds()
    await _log(
        "stage3_stakes",
        "stage_complete",
        {
            "rankings": result.idea_rankings,
            "n_sampled": detail["n_sampled"],
            "n_money_voters": detail["n_money_voters"],
            "n_social_voters": detail["n_social_voters"],
            "duration_s": dt,
            "total_cost_usd": total_cost,
        },
    )
    async with get_connection() as db:
        await db.execute(
            "UPDATE runs SET status = ?, completed_at = ?, total_cost_usd = ? WHERE id = ?",
            (RunStatus.complete.value, datetime.now(timezone.utc).isoformat(), total_cost, run_id),
        )
        await db.commit()

    return Stage3Response(
        run_id=run_id,
        n_sampled=detail["n_sampled"],
        n_money_voters=detail["n_money_voters"],
        n_social_voters=detail["n_social_voters"],
        duration_s=dt,
        total_cost_usd=total_cost,
        use_real_llm=settings.use_real_llm,
        ideas=detail["ideas"],
        rankings=result.idea_rankings,
        by_nationality=detail["by_nationality"],
        by_archetype=detail["by_archetype"],
        by_income=detail["by_income"],
    )


class Stage4Request(BaseModel):
    ideas: list[IdeaIn] = Field(..., min_length=1, max_length=5)
    rounds: int = Field(4, ge=2, le=6)
    network_size: int = Field(50, ge=10, le=80)
    seed: int | None = None


class Stage4IdeaDetail(BaseModel):
    idea: dict
    network: dict
    summaries: list[dict]
    amplifiers: int
    killers: int
    flips_to_positive: int
    flips_to_negative: int
    nationality_delta_mean: dict[str, float]
    archetype_delta_mean: dict[str, float]
    verdict: str


class Stage4Response(BaseModel):
    run_id: str
    duration_s: float
    total_cost_usd: float
    use_real_llm: bool
    rounds: int
    network_size: int
    details: list[Stage4IdeaDetail]


@app.post("/api/runs/stage4", response_model=Stage4Response)
async def post_stage4(req: Stage4Request) -> Stage4Response:
    agents = await _load_all_agents()
    if not agents:
        raise HTTPException(
            status_code=400,
            detail="No agents in DB. Run: uv run python -m uae_sim.agents.seed_db --n 200",
        )

    ideas_payload = [
        {"id": idea.id or f"idea_{i + 1}", "text": idea.text} for i, idea in enumerate(req.ideas)
    ]
    brief = Brief(
        mode=RunMode.generate,
        goal_text=f"Stage 4 equilibrium against {len(ideas_payload)} ideas",
    )
    run_id = uuid4().hex
    now = datetime.now(timezone.utc).isoformat()
    async with get_connection() as db:
        await db.execute(
            "INSERT INTO runs (id, brief_json, status, validation_status, created_at, total_cost_usd) "
            "VALUES (?, ?, ?, ?, ?, 0.0)",
            (run_id, brief.model_dump_json(), RunStatus.running.value, "unverified", now),
        )
        await db.commit()

    kb = load_knowledge()
    world_state = await fetch_world_state(brief)

    async def _log(stage: str, event_type: str, payload: dict) -> None:
        ts = datetime.now(timezone.utc).isoformat()
        async with get_connection() as db:
            await db.execute(
                "INSERT INTO run_events (run_id, stage, event_type, payload_json, ts) "
                "VALUES (?, ?, ?, ?, ?)",
                (run_id, stage, event_type, json.dumps(payload, ensure_ascii=False), ts),
            )
            await db.commit()

    await _log(
        "stage4_equilibrium",
        "stage_started",
        {"n_ideas": len(ideas_payload), "rounds": req.rounds, "network_size": req.network_size},
    )

    t0 = datetime.now(timezone.utc)
    try:
        result, details, total_cost = await run_equilibrium(
            ideas=ideas_payload,
            kb=kb,
            agents=agents,
            world_state=world_state,
            rounds=req.rounds,
            network_size=req.network_size,
            seed=req.seed,
        )
    except Exception as exc:  # noqa: BLE001
        await _log("stage4_equilibrium", "stage_failed", {"error": f"{type(exc).__name__}: {exc}"})
        async with get_connection() as db:
            await db.execute(
                "UPDATE runs SET status = ?, completed_at = ? WHERE id = ?",
                (RunStatus.failed.value, datetime.now(timezone.utc).isoformat(), run_id),
            )
            await db.commit()
        raise HTTPException(status_code=500, detail=str(exc))

    dt = (datetime.now(timezone.utc) - t0).total_seconds()
    # Strip per-agent trajectories from the API response (they're huge); keep
    # them only in the run_events log for forensic drill-down.
    trimmed = []
    for d in details:
        trimmed.append(
            Stage4IdeaDetail(
                idea=d["idea"],
                network=d["network"],
                summaries=d["summaries"],
                amplifiers=d["amplifiers"],
                killers=d["killers"],
                flips_to_positive=d["flips_to_positive"],
                flips_to_negative=d["flips_to_negative"],
                nationality_delta_mean=d["nationality_delta_mean"],
                archetype_delta_mean=d["archetype_delta_mean"],
                verdict=d["verdict"],
            )
        )

    await _log(
        "stage4_equilibrium",
        "stage_complete",
        {
            "trajectories": result.idea_trajectories,
            "details": [d.model_dump() for d in trimmed],
            "duration_s": dt,
            "total_cost_usd": total_cost,
        },
    )
    async with get_connection() as db:
        await db.execute(
            "UPDATE runs SET status = ?, completed_at = ?, total_cost_usd = ? WHERE id = ?",
            (RunStatus.complete.value, datetime.now(timezone.utc).isoformat(), total_cost, run_id),
        )
        await db.commit()

    return Stage4Response(
        run_id=run_id,
        duration_s=dt,
        total_cost_usd=total_cost,
        use_real_llm=settings.use_real_llm,
        rounds=req.rounds,
        network_size=req.network_size,
        details=trimmed,
    )


class FullRunRequest(BaseModel):
    mode: str = Field("reaction", pattern="^(reaction|generate)$")
    # Reaction mode
    campaign_text: str | None = None
    alternatives: list[str] = Field(default_factory=list, max_length=4)
    # Generate mode
    goal_text: str | None = None
    top_n: int = Field(6, ge=2, le=10)
    # Shared
    brand_context: str | None = None
    target_segments: list[str] | None = None
    sample_size: int = Field(80, ge=20, le=200)
    rounds: int = Field(4, ge=2, le=6)
    network_size: int = Field(50, ge=10, le=80)
    seed: int | None = None


class FullRunResponse(BaseModel):
    run_id: str
    mode: str
    duration_s: float
    total_cost_usd: float
    use_real_llm: bool
    ideas: list[dict]
    generated_pool: list[dict] = []  # populated in generate mode (Stage 1 output)
    ranked_ideas: list[dict]
    segment_heatmap: dict
    key_insights: list[str]
    confidence: str
    watch_outs: list[str]
    markdown_report: str
    markdown_path: str
    stage_costs: dict[str, float]


class FullRunStarted(BaseModel):
    run_id: str
    status: str
    mode: str


@app.post("/api/runs/full", response_model=FullRunStarted, status_code=202)
async def post_full(req: FullRunRequest) -> FullRunStarted:
    """Kick off the full pipeline in the background. Returns immediately
    with a run_id; the client subscribes to ``/api/runs/{run_id}/stream``
    for live event progress, or polls ``/api/runs/{run_id}`` for the
    consolidated state when complete.
    """
    agents = await _load_all_agents()
    if not agents:
        raise HTTPException(
            status_code=400,
            detail="No agents in DB. Run: uv run python -m uae_sim.agents.seed_db --n 200",
        )

    if req.mode == "reaction":
        if not req.campaign_text:
            raise HTTPException(status_code=400, detail="reaction mode requires campaign_text")
        ideas: list[dict] = [{"id": "idea_a", "text": req.campaign_text}]
        for i, alt in enumerate(req.alternatives, start=2):
            if alt and alt.strip():
                ideas.append({"id": f"idea_{chr(96 + i)}", "text": alt.strip()})
        brief = Brief(
            mode=RunMode.reaction,
            campaign_text=req.campaign_text,
            brand_context=req.brand_context,
            target_segments=req.target_segments,
        )
    else:  # generate
        if not req.goal_text:
            raise HTTPException(status_code=400, detail="generate mode requires goal_text")
        ideas = []
        brief = Brief(
            mode=RunMode.generate,
            goal_text=req.goal_text,
            brand_context=req.brand_context,
            target_segments=req.target_segments,
        )

    run_id = uuid4().hex
    now = datetime.now(timezone.utc).isoformat()
    async with get_connection() as db:
        await db.execute(
            "INSERT INTO runs (id, brief_json, status, validation_status, created_at, total_cost_usd) "
            "VALUES (?, ?, ?, ?, ?, 0.0)",
            (run_id, brief.model_dump_json(), RunStatus.running.value, "unverified", now),
        )
        await db.commit()

    asyncio.create_task(_execute_full_run(run_id, req, brief, ideas, agents))
    return FullRunStarted(run_id=run_id, status="running", mode=req.mode)


async def _execute_full_run(
    run_id: str,
    req: "FullRunRequest",
    brief: Brief,
    ideas: list[dict],
    agents: list[Agent],
) -> None:
    """Background pipeline executor. All progress goes through run_events;
    the SSE endpoint relays it to the UI as it lands.
    """
    kb = load_knowledge()
    world_state = await fetch_world_state(brief)

    async def _log(stage: str, event_type: str, payload: dict) -> None:
        ts = datetime.now(timezone.utc).isoformat()
        async with get_connection() as db:
            await db.execute(
                "INSERT INTO run_events (run_id, stage, event_type, payload_json, ts) "
                "VALUES (?, ?, ?, ?, ?)",
                (run_id, stage, event_type, json.dumps(payload, ensure_ascii=False), ts),
            )
            await db.commit()

    await _log("full", "pipeline_started", {"mode": req.mode, "n_ideas": len(ideas)})

    t0 = datetime.now(timezone.utc)
    stage_costs = {"stage1": 0.0, "stage2": 0.0, "stage3": 0.0, "stage4": 0.0, "stage5": 0.0}
    generated_pool: list[dict] = []

    try:
        # Stage 1 â€” generate mode only
        if req.mode == "generate":
            _typed, generated_pool, gen_resp = await run_generate(brief, kb, world_state)
            stage_costs["stage1"] = gen_resp.cost_usd
            await _log(
                "stage1_generate",
                "stage_complete",
                {
                    "n_generated": len(generated_pool),
                    "ideas": generated_pool,
                    "cost_usd": gen_resp.cost_usd,
                },
            )
            selected = select_diverse(generated_pool, n=req.top_n)
            ideas = [{"id": s["id"], "text": s["text"]} for s in selected]

        # Stage 2 per idea
        s2_payload: dict[str, dict] = {}
        for idea in ideas:
            aggregated, details, cost = await run_adversarial(
                idea=idea["text"], kb=kb, agents=agents, world_state=world_state, max_critics=10
            )
            stage_costs["stage2"] += cost
            s2_payload[idea["id"]] = stage2_payload_from_run(aggregated, details)
            await _log(
                "stage2_adversarial",
                "stage_complete",
                {"idea_id": idea["id"], **s2_payload[idea["id"]], "cost_usd": cost},
            )

        # Stage 3
        s3_result, s3_detail, s3_cost = await run_stakes(
            ideas=ideas,
            kb=kb,
            agents=agents,
            world_state=world_state,
            sample_size=req.sample_size,
            seed=req.seed,
        )
        stage_costs["stage3"] = s3_cost
        s3_payload = {
            "ideas": s3_detail["ideas"],
            "rankings": s3_result.idea_rankings,
            "by_nationality": s3_detail["by_nationality"],
            "by_archetype": s3_detail["by_archetype"],
            "by_emirate": s3_detail["by_emirate"],
            "by_nationality_archetype": s3_detail["by_nationality_archetype"],
            "segment_voter_counts": s3_detail["segment_voter_counts"],
        }
        await _log("stage3_stakes", "stage_complete", {**s3_payload, "cost_usd": s3_cost})

        # Stage 4
        s4_result, s4_details, s4_cost = await run_equilibrium(
            ideas=ideas,
            kb=kb,
            agents=agents,
            world_state=world_state,
            rounds=req.rounds,
            network_size=req.network_size,
            seed=req.seed,
        )
        stage_costs["stage4"] = s4_cost
        s4_payload = [
            {k: v for k, v in d.items() if k != "agent_trajectories"} for d in s4_details
        ]
        await _log(
            "stage4_equilibrium",
            "stage_complete",
            {
                "trajectories": s4_result.idea_trajectories,
                "details": s4_payload,
                "cost_usd": s4_cost,
            },
        )

        # Stage 5
        report, syn_resp = await run_synthesis(
            brief=brief,
            ideas=ideas,
            stage2=s2_payload,
            stage3=s3_payload,
            stage4=s4_payload,
            world_state=world_state,
            kb=kb,
        )
        stage_costs["stage5"] = syn_resp.cost_usd

    except Exception as exc:  # noqa: BLE001
        logging.exception("full pipeline failed: run_id=%s", run_id)
        await _log("full", "pipeline_failed", {"error": f"{type(exc).__name__}: {exc}"})
        async with get_connection() as db:
            await db.execute(
                "UPDATE runs SET status = ?, completed_at = ? WHERE id = ?",
                (RunStatus.failed.value, datetime.now(timezone.utc).isoformat(), run_id),
            )
            await db.commit()
        return

    md_path = save_report_markdown(run_id, report, settings.data_dir)
    total_cost = sum(stage_costs.values())
    dt = (datetime.now(timezone.utc) - t0).total_seconds()

    await _log(
        "stage5_synthesis",
        "stage_complete",
        {
            "ranked_ideas": report.ranked_ideas,
            "segment_heatmap": report.segment_heatmap,
            "key_insights": report.key_insights,
            "confidence": report.confidence,
            "watch_outs": report.watch_outs,
            "markdown_report": report.markdown_report,
            "markdown_path": str(md_path),
            "cost_usd": stage_costs["stage5"],
            "stage_costs": stage_costs,
            "total_cost_usd": total_cost,
            "duration_s": dt,
            "ideas": ideas,
            "generated_pool": generated_pool,
            "mode": req.mode,
        },
    )
    await _log(
        "full",
        "pipeline_complete",
        {
            "run_id": run_id,
            "mode": req.mode,
            "duration_s": dt,
            "total_cost_usd": total_cost,
            "stage_costs": stage_costs,
        },
    )
    async with get_connection() as db:
        await db.execute(
            "UPDATE runs SET status = ?, completed_at = ?, total_cost_usd = ? WHERE id = ?",
            (RunStatus.complete.value, datetime.now(timezone.utc).isoformat(), total_cost, run_id),
        )
        await db.commit()


@app.get("/api/runs", response_model=list[RunListItem])
async def list_runs(limit: int = 20) -> list[RunListItem]:
    async with get_connection() as db:
        async with db.execute(
            "SELECT id, brief_json, status, validation_status, created_at, completed_at, total_cost_usd "
            "FROM runs ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ) as cur:
            rows = await cur.fetchall()
    out: list[RunListItem] = []
    for r in rows:
        try:
            brief = json.loads(r[1])
            idea = brief.get("campaign_text") or brief.get("goal_text")
        except Exception:
            idea = None
        out.append(
            RunListItem(
                id=r[0],
                status=r[2],
                validation_status=r[3],
                created_at=r[4],
                completed_at=r[5],
                total_cost_usd=r[6],
                idea=idea,
            )
        )
    return out


@app.get("/api/runs/{run_id}", response_model=RunDetail)
async def get_run(run_id: str) -> RunDetail:
    async with get_connection() as db:
        async with db.execute(
            "SELECT id, brief_json, status, validation_status, created_at, completed_at, total_cost_usd "
            "FROM runs WHERE id = ?",
            (run_id,),
        ) as cur:
            row = await cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="run not found")
    async with get_connection() as db:
        async with db.execute(
            "SELECT stage, event_type, payload_json, ts FROM run_events WHERE run_id = ? ORDER BY id ASC",
            (run_id,),
        ) as cur:
            ev_rows = await cur.fetchall()
    events = [
        RunEventOut(stage=e[0], event_type=e[1], payload=json.loads(e[2]), ts=e[3])
        for e in ev_rows
    ]
    return RunDetail(
        id=row[0],
        brief=json.loads(row[1]),
        status=row[2],
        validation_status=row[3],
        created_at=row[4],
        completed_at=row[5],
        total_cost_usd=row[6],
        events=events,
    )


# --- SSE: live progress feed for a run ---------------------------------------


_TERMINAL_EVENTS = {("full", "pipeline_complete"), ("full", "pipeline_failed")}


@app.get("/api/runs/{run_id}/stream")
async def stream_run(run_id: str):
    """SSE event stream for a run.

    Emits one SSE event per row added to ``run_events`` for this run, with
    the row's event_type as the SSE event name and the payload (plus stage
    and ts) as JSON in ``data``. Closes when a terminal full-pipeline event
    lands, or when ``runs.status`` reaches ``complete``/``failed``.
    """

    # Verify the run exists up-front so 404s don't disguise as empty streams.
    async with get_connection() as db:
        async with db.execute("SELECT 1 FROM runs WHERE id = ?", (run_id,)) as cur:
            if not await cur.fetchone():
                raise HTTPException(status_code=404, detail="run not found")

    async def event_gen():
        last_id = 0
        idle_ticks = 0
        max_total_seconds = 1800  # 30 min hard ceiling
        started = datetime.now(timezone.utc)

        while True:
            async with get_connection() as db:
                async with db.execute(
                    "SELECT id, stage, event_type, payload_json, ts FROM run_events "
                    "WHERE run_id = ? AND id > ? ORDER BY id ASC",
                    (run_id, last_id),
                ) as cur:
                    rows = await cur.fetchall()

            for r in rows:
                last_id = r[0]
                idle_ticks = 0
                payload = json.loads(r[3])
                yield {
                    "event": r[2],
                    "data": json.dumps(
                        {"stage": r[1], "event_type": r[2], "payload": payload, "ts": r[4]},
                        ensure_ascii=False,
                    ),
                }
                if (r[1], r[2]) in _TERMINAL_EVENTS:
                    return

            # Cheap status poll so we can also close on external termination.
            async with get_connection() as db:
                async with db.execute(
                    "SELECT status FROM runs WHERE id = ?", (run_id,)
                ) as cur:
                    s = await cur.fetchone()
            if s and s[0] in ("complete", "failed"):
                return

            idle_ticks += 1
            if idle_ticks > 10:
                # Heartbeat so reverse proxies don't kill the connection.
                yield {"event": "heartbeat", "data": json.dumps({"ts": datetime.now(timezone.utc).isoformat()})}
                idle_ticks = 0

            if (datetime.now(timezone.utc) - started).total_seconds() > max_total_seconds:
                yield {"event": "stream_timeout", "data": json.dumps({"ts": datetime.now(timezone.utc).isoformat()})}
                return

            await asyncio.sleep(0.4)

    return EventSourceResponse(event_gen())


# --- agent inspector ---------------------------------------------------------


class AgentDetail(BaseModel):
    id: str
    archetype: str
    nationality: str
    income_tier: str
    emirate: str
    residency: str
    primary_language: str
    secondary_languages: list[dict]
    narrative: str
    behavioral_notes: str
    created_at: str


class SegmentRow(BaseModel):
    nationality: str
    archetype: str
    count: int


@app.get("/api/agents/segments", response_model=list[SegmentRow])
async def get_segments() -> list[SegmentRow]:
    """Per-(nationality, archetype) cell agent counts, for the inspector grid."""
    async with get_connection() as db:
        async with db.execute(
            "SELECT nationality, archetype, COUNT(*) FROM agents "
            "GROUP BY nationality, archetype ORDER BY nationality, archetype"
        ) as cur:
            rows = await cur.fetchall()
    return [SegmentRow(nationality=r[0], archetype=r[1], count=r[2]) for r in rows]


class AgentListItem(BaseModel):
    id: str
    nationality: str
    archetype: str
    emirate: str
    income_tier: str
    primary_language: str


@app.get("/api/agents", response_model=list[AgentListItem])
async def list_agents(
    nationality: str | None = None,
    archetype: str | None = None,
    emirate: str | None = None,
    limit: int = 50,
) -> list[AgentListItem]:
    """Filtered agent list for the inspector grid drill-down."""
    where: list[str] = []
    params: list = []
    if nationality:
        where.append("nationality = ?")
        params.append(nationality)
    if archetype:
        where.append("archetype = ?")
        params.append(archetype)
    if emirate:
        where.append("emirate = ?")
        params.append(emirate)
    where_clause = ("WHERE " + " AND ".join(where)) if where else ""
    sql = (
        "SELECT id, nationality, archetype, emirate, income_tier, language_profile_json "
        f"FROM agents {where_clause} ORDER BY id ASC LIMIT ?"
    )
    params.append(int(limit))
    async with get_connection() as db:
        async with db.execute(sql, params) as cur:
            rows = await cur.fetchall()
    out: list[AgentListItem] = []
    for r in rows:
        lp = LanguageProfile.model_validate_json(r[5])
        out.append(
            AgentListItem(
                id=r[0],
                nationality=r[1],
                archetype=r[2],
                emirate=r[3],
                income_tier=r[4],
                primary_language=lp.primary.value,
            )
        )
    return out


@app.get("/api/agents/{agent_id}", response_model=AgentDetail)
async def get_agent(agent_id: str) -> AgentDetail:
    async with get_connection() as db:
        async with db.execute(
            "SELECT id, archetype, nationality, income_tier, emirate, residency, "
            "language_profile_json, narrative, behavioral_notes, created_at "
            "FROM agents WHERE id = ?",
            (agent_id,),
        ) as cur:
            row = await cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="agent not found")
    lp = LanguageProfile.model_validate_json(row[6])
    return AgentDetail(
        id=row[0],
        archetype=row[1],
        nationality=row[2],
        income_tier=row[3],
        emirate=row[4],
        residency=row[5],
        primary_language=lp.primary.value,
        secondary_languages=[
            {"language": s.language.value, "proficiency": s.proficiency.value}
            for s in lp.secondaries
        ],
        narrative=row[7] or "",
        behavioral_notes=row[8] or "",
        created_at=row[9],
    )


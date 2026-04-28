"""Minimal FastAPI surface so the frontend can drive the engine.

This is a thin slice — not the full Step 10 API. It exposes only what the
single-page UI in `frontend/src/app/page.tsx` needs:
- agent population summary (sanity that the synthetic pool is healthy)
- POST a campaign idea, run Stage 2 (adversarial gauntlet) end-to-end
- list recent runs and pull the event log for one run

Mock-LLM stays the default (settings.use_real_llm=False); no Anthropic API
calls happen unless the user flips USE_REAL_LLM in .env.
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import settings
from .db import get_connection, init_db
from .knowledge import load_knowledge
from .knowledge.world_state import fetch_world_state
from .models import Agent, Brief, LanguageProfile, RunMode, RunStatus
from .pipeline.stage2_adversarial import run_adversarial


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

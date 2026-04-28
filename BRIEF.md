# UAE Insurance Marketing Simulator — v1 Build Brief

## Read this first

You are Claude Code, an AI coding agent. This document is your **complete working contract** for this project. Read it fully before writing any code. Refer back to it whenever you're unsure.

The user (the developer) wants to build this with you in **strict step-by-step mode**. You will:

1. Build **only one numbered step** at a time from the build plan below.
2. After completing a step, **stop**. Output a clear summary of what was built, the manual test the user should run, and wait for explicit confirmation.
3. **Never skip ahead.** Never combine steps. Never anticipate the next step.
4. If something fails or is ambiguous, **stop and ask** rather than guessing.
5. If the user requests a change that would violate a locked architectural decision (see "Locked decisions" below), push back politely and explain why before proceeding.

This is a **prototype for local testing**. It is not a product. Optimize for clarity, modularity, and ease of iteration — not for performance, scale, or production-readiness.

---

## 1. The mission

We are building a synthetic-population simulator that predicts how UAE insurance buyers will react to marketing campaigns and offers, segmented by demographic, language, and behavior.

The simulator runs in two modes:

- **Reaction mode** — Given a campaign or offer, predict how each segment of UAE society reacts (sentiment, participation, downstream behavior).
- **Generate mode** — Given a marketing goal, generate candidate ideas, simulate their reception, and return a ranked list of winners with reasoning.

The end-user is a marketing strategist deciding what campaign to run. The product helps them avoid expensive misfires by testing ideas against synthetic UAE consumers before any media spend.

**This is v1 — a single-user, locally-run prototype.** Success is measured by:
- Predictions feel directionally correct to a UAE marketing expert
- Different segments produce noticeably different reactions (no homogenization)
- Same campaign produces stable predictions across reruns
- A run completes in under 15 minutes
- A run costs under $5 in Anthropic API calls
- Code is modular enough that prompts, agent counts, and segments can be tweaked without rewrites

This is an in-house validation tool, not a product for sale. The user is the audience. Optimize for: introspection (the user can always see why the system reached a conclusion), iteration speed (prompts and segments are easy to tweak), and honest tracking (the system records every prediction so its accuracy can be measured against real outcomes over time). Polish, multi-user features, and production hardening are explicit non-goals.

---

## 2. Locked architectural decisions

These are NOT up for debate during the build. If a better approach occurs to you, note it as a comment but do not implement it. We can revisit after v1 is working.

### Stack
- **OS target:** Windows 11 + WSL2 (Ubuntu). All commands assume bash in WSL.
- **Backend:** Python 3.11+ managed with `uv`. No conda, no system Python.
- **Frontend:** Next.js 14+ (App Router) + React + TypeScript + Tailwind, managed with `pnpm`. D3.js for visualizations. No Three.js.
- **Storage:** SQLite for structured data, local filesystem for static knowledge files. No Postgres, no vector DB.
- **API server:** FastAPI with Server-Sent Events (SSE) for live progress streaming.
- **LLM provider:** Anthropic Claude API only.
- **Models:** `claude-sonnet-4-5` for orchestration and reasoning-heavy steps; `claude-haiku-4-5` for high-volume bounded calls.
- **Web search for real-time enrichment:** Anthropic's built-in web search tool (Option A — pre-run brief enrichment only).
- **Async:** `asyncio` + `httpx` (or the `anthropic` SDK's async client). All agent calls run concurrently with bounded parallelism.
- **Config:** YAML for prompts and segment definitions, `.env` for secrets.

### Data model
- ~200 synthetic agents at v1
- Agent dimensions:
  - **Insurance buyer archetype** (mandatory motor / mandatory health / self-paid health / life-savings / home-contents / specialty)
  - **Nationality cluster** (Emirati / Western expat / Arab expat / South Asian professional / South Asian working-class / Filipino-SE Asian / Other)
  - **Income tier** (<5K / 5-15K / 15-40K / 40-80K / 80K+ AED monthly)
  - **Emirate** (Dubai / Abu Dhabi / Sharjah / Northern Emirates)
  - **Residency length** (<2y / 2-7y / 7-15y / 15+y / Emirati)
  - **Language profile** — primary language + up to 2 secondaries, each with proficiency. Languages: English, Arabic-Khaleeji, Arabic-Levantine/Egyptian, Hindi/Urdu, Malayalam, Tagalog
- Sampling is statistically weighted to reflect real UAE insurance-buyer population proportions

### Pipeline (the engine)
The simulation runs in 5 stages:

1. **Generate** (only in generate mode) — Sonnet produces 20-30 candidate ideas
2. **Adversarial gauntlet** — Each idea attacked by demographic critic agents (Haiku, parallel)
3. **Stakes test** — Surviving ideas presented to ~100 sampled agents who allocate scarce simulated resources (attention, money, social shares). Forces revealed-preference behavior. (Haiku, parallel)
4. **Equilibrium simulation** — Top ideas dropped into a small social network (~50 agents with relationship edges). Multi-turn: agents react, see neighbors' reactions, update. (Haiku for individual reactions, Sonnet for synthesis per step.)
5. **Synthesis** — Sonnet reads all stage outputs and produces final ranked report with segment breakdowns

In **reaction mode**, Stage 1 is skipped — the user-supplied campaign IS the input to Stage 2.

### Frontend
- **UAE map view** — Stylized SVG map of UAE divided by emirate. Each emirate fills with color based on aggregate predicted reception. Clicking shows segment breakdown.
- **Segment grid view** — Rows × columns of segments (e.g. nationality × archetype) with color-coded reception cells. Sortable, filterable.
- **Run progress view** — Live SSE feed showing pipeline stage progress with agent-count completion.
- **No animations beyond simple transitions.** No Three.js. No 3D. Function over fashion.

### What is OUT of scope for v1
- Authentication, multi-user
- Cloud deployment
- Per-agent web search (Option B)
- Categories beyond insurance
- Languages beyond the 6 chosen
- Equilibrium-stage network animation
- Validation against real campaigns (we'll design hooks but not build)
- Any feature not explicitly named in this brief

### Validation & introspection (always-on)

- Every run's predictions are persisted to the `runs` and `reactions` tables with a `validation_status` field defaulting to `unverified`.
- Each run gets a stable `run_id` (UUID) that survives across reboots and can be referenced later.
- The DB schema includes a `real_outcomes` table (`run_id`, `idea_id`, `outcome_json`, `recorded_at`) for later reconciliation. Empty for now, but the schema must exist from Step 1.
- Every recommendation in the final synthesis report links back to the underlying critic objections, stakes votes, and equilibrium trajectory data.
- Every UI view supports an "Inspect" mode that shows the underlying agent reasoning, not just the aggregate.

---

## 3. Project structure

The project lives in two top-level folders:

```
uae-sim/
├── BRIEF.md                  ← this document
├── .env.example
├── .gitignore
├── README.md
├── backend/
│   ├── pyproject.toml        ← uv-managed
│   ├── uv.lock
│   ├── .python-version
│   ├── src/
│   │   └── uae_sim/
│   │       ├── __init__.py
│   │       ├── config.py             ← loads .env, YAML configs
│   │       ├── models.py             ← Pydantic data models
│   │       ├── db.py                 ← SQLite setup, schema
│   │       ├── llm.py                ← Anthropic client wrapper, model routing
│   │       ├── knowledge/            ← static UAE knowledge base
│   │       │   ├── uae_demographics.yaml
│   │       │   ├── insurance_buyer_archetypes.yaml
│   │       │   ├── language_groups.yaml
│   │       │   ├── nationality_clusters.yaml
│   │       │   └── world_state.py    ← runtime web-search enrichment
│   │       ├── agents/
│   │       │   ├── sampler.py        ← samples ~200 agents from joint distributions
│   │       │   ├── persona.py        ← persona rendering for prompts
│   │       │   └── memory.py         ← simple agent memory (SQLite-backed)
│   │       ├── pipeline/
│   │       │   ├── runner.py         ← orchestrates the 5 stages
│   │       │   ├── stage1_generate.py
│   │       │   ├── stage2_adversarial.py
│   │       │   ├── stage3_stakes.py
│   │       │   ├── stage4_equilibrium.py
│   │       │   └── stage5_synthesis.py
│   │       ├── prompts/              ← YAML prompt templates
│   │       │   ├── generator.yaml
│   │       │   ├── critic.yaml
│   │       │   ├── stakes.yaml
│   │       │   ├── equilibrium.yaml
│   │       │   └── synthesis.yaml
│   │       └── api/
│   │           ├── server.py         ← FastAPI app
│   │           └── routes.py         ← endpoints + SSE
│   ├── tests/
│   └── data/                          ← runtime SQLite, run history
│       └── .gitkeep
└── frontend/
    ├── package.json                  ← pnpm
    ├── pnpm-lock.yaml
    ├── tsconfig.json
    ├── tailwind.config.ts
    ├── next.config.mjs
    ├── src/
    │   ├── app/
    │   │   ├── layout.tsx
    │   │   ├── page.tsx              ← landing / brief input
    │   │   └── runs/
    │   │       └── [id]/page.tsx     ← run results page
    │   ├── components/
    │   │   ├── BriefForm.tsx
    │   │   ├── ProgressFeed.tsx
    │   │   ├── UAEMap.tsx            ← D3 + SVG
    │   │   ├── SegmentGrid.tsx
    │   │   └── AgentInspector.tsx
    │   ├── lib/
    │   │   ├── api.ts                ← fetch wrapper
    │   │   └── sse.ts                ← SSE client
    │   └── data/
    │       └── uae-emirates.json     ← topojson for map
    └── public/
```

This structure is **the contract**. Don't reorganize. If you think a file belongs elsewhere, leave a comment but follow the structure.

---

## 4. Ground rules

### Code style
- Type hints on all Python functions. Return types explicit.
- Pydantic models for any data crossing a boundary (API, LLM, DB).
- TypeScript strict mode on the frontend.
- No `any` types unless genuinely unavoidable, and commented if so.
- Functions short. If a function exceeds ~40 lines, refactor.
- Comments explain *why*, not *what*.

### LLM call discipline
- Every LLM call goes through `uae_sim/llm.py`. Never call the API directly from a stage file.
- All agent prompts are in `uae_sim/prompts/*.yaml`. Never inline a prompt in code.
- Every LLM call has retry logic (exponential backoff, max 3 retries) and timeout (60s).
- Every LLM call logs: model, token count, cost estimate, duration. To a local logfile.
- Concurrent calls bounded — never more than 20 in flight at once for Haiku, 5 for Sonnet.

### Cost discipline
- The full pipeline must cost <$5 per run. Add a pre-run estimator that warns if a run will exceed budget.
- Cache static prompt prefixes (agent personas) using Anthropic prompt caching where possible.

### Errors
- API failures: retry with backoff, then surface the error clearly. Never silently swallow.
- Validation failures: pydantic raises, we let it bubble.
- LLM returns malformed JSON: log raw response, retry once with stricter prompt, then fail loudly.

### Testing
- Each step in the build plan has a manual test. Run it. Confirm it passes before stopping at the gate.
- Unit tests are nice-to-have for v1, not required. We're prototyping.

### Communication
- After each step, output a structured summary in this format:

```
## Step N complete: [short title]

### What was built
- [bullets]

### Files created/modified
- [paths]

### How to test it manually
1. [exact commands]
2. [expected output]

### Notes / things I want to flag
- [anything ambiguous, anything I deferred, anything that surprised me]

### Awaiting your confirmation to proceed to Step N+1.
```

Then **stop**. Do not start the next step.

---

## 5. Locked decisions reference (use this if you're tempted to deviate)

| Topic | Decision | Don't do this instead |
|---|---|---|
| Frontend framework | Next.js + React | Vue, Svelte, vanilla |
| 3D / fancy viz | None | Three.js, WebGL, advanced animation |
| Map rendering | SVG + D3 | Canvas, MapboxGL, Leaflet |
| Backend framework | FastAPI | Flask, Django, Express |
| Async lib | asyncio | trio, gevent |
| DB | SQLite | Postgres, MongoDB, Supabase |
| Vector store | None — no semantic memory in v1 | Pinecone, Qdrant, pgvector |
| Workflow framework | None — custom runner | LangChain, LangGraph, Temporal |
| Package mgmt (Python) | uv | poetry, pip+venv, conda |
| Package mgmt (JS) | pnpm | npm, yarn |
| Auth | None | Auth0, Clerk, anything |
| Streaming | SSE | WebSockets, polling |
| Visualization library | D3 | Chart.js, Recharts, Plotly |
| Models | Sonnet 4.5 + Haiku 4.5 mix | All-Sonnet, all-Haiku, GPT-anything |

---

## 6. The build plan

The 11-step build plan is in `BUILD_PLAN.md` (will be added by the user before Step 1).

You will execute one numbered step at a time. After each, stop and await confirmation per the rules in Section 4.

**Do not start any step until the user pastes the prompt for that step.**

When the user says "begin Step 1," read `BUILD_PLAN.md`, execute only Step 1, and stop.

---

## End of brief
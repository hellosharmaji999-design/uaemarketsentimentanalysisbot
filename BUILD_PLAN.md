# UAE Insurance Marketing Simulator — v1 Build Plan

## How to use this document

This is the step-by-step build sequence. You (Claude Code) execute **one step at a time**, then **stop** and wait for explicit confirmation from the user before starting the next.

Each step below has six sections:

1. **Goal** — what this step achieves
2. **Why this step exists** — the reasoning, so you don't drift
3. **Deliverables** — the concrete files/code to produce
4. **Definition of done** — the bar that must be met
5. **Manual test** — exactly what the user runs to verify
6. **Gate** — what to output when stopping, and what to wait for

If a step fails the manual test, debug it before moving on. **Never skip ahead.** If the user reports a problem after a step is "done," fix it before proceeding.

---

## Step 0 — Project bootstrap

### Goal
Create the empty project skeleton with both backend and frontend scaffolding, version control, and dependency files. No application logic yet.

### Why this step exists
A clean foundation prevents weeks of "why is this broken?" later. We commit to the project structure from `BRIEF.md` Section 3 before anyone writes code.

### Deliverables
- `git init` + `.gitignore` (Python, Node, env files, SQLite db, OS junk)
- `README.md` with project name, one-paragraph description, and a "Setup" section
- `.env.example` with `ANTHROPIC_API_KEY=` placeholder
- `backend/` initialized with `uv init`, Python 3.11+ pinned via `.python-version`
- `backend/pyproject.toml` with these initial deps: `anthropic`, `fastapi`, `uvicorn[standard]`, `pydantic`, `pydantic-settings`, `pyyaml`, `httpx`, `aiosqlite`, `sse-starlette`, `python-dotenv`
- `backend/src/uae_sim/__init__.py` (empty package marker)
- `backend/data/.gitkeep` (so the empty data folder is tracked)
- `frontend/` initialized with `pnpm create next-app@latest` (TypeScript, Tailwind, App Router, src/ dir, no ESLint config interactive prompts — accept defaults otherwise)
- `frontend/` deps added: `d3`, `@types/d3`, `topojson-client`, `@types/topojson-client`
- Both `backend/` and `frontend/` have a working "hello world": `uv run python -c "print('ok')"` works in backend, `pnpm dev` boots Next.js on port 3000

### Definition of done
- `git status` shows a clean tree after a fresh commit
- `cd backend && uv sync` runs without error
- `cd frontend && pnpm install && pnpm dev` boots successfully
- Both folders have correct lockfiles checked in

### Manual test
The user opens two terminals in WSL:

```bash
# Terminal 1
cd ~/projects/uae-sim/backend
uv sync
uv run python -c "import anthropic, fastapi, pydantic; print('backend ok')"

# Terminal 2
cd ~/projects/uae-sim/frontend
pnpm install
pnpm dev
```

Expected: Terminal 1 prints `backend ok`. Terminal 2 prints "Ready" and serves on http://localhost:3000.

### Gate
Output the standard Step Complete summary. **STOP.** Wait for user to confirm both checks pass before proceeding to Step 1.

---

## Step 1 — Config, models, and database schema

### Goal
Define the core data shapes (Pydantic models), config loading, and the SQLite schema. No business logic yet — just the skeleton that everything else hangs on.

### Why this step exists
Strong typing from day one prevents 80% of debugging later. The DB schema in particular is the contract that the agent layer, pipeline, and API all share.

### Deliverables
- `backend/src/uae_sim/config.py` — Pydantic Settings class loading `.env`, exposing `anthropic_api_key`, `db_path`, `data_dir`, `default_run_budget_usd` (default 5.0)
- `backend/src/uae_sim/models.py` — Pydantic models for:
  - `Language` (enum: `english`, `arabic_khaleeji`, `arabic_levantine_egyptian`, `hindi_urdu`, `malayalam`, `tagalog`)
  - `LanguageProficiency` (enum: `native`, `fluent`, `conversational`, `basic`)
  - `LanguageProfile` (primary: Language, secondaries: list of (Language, LanguageProficiency), max 2 secondaries)
  - `BuyerArchetype` (enum, 6 values per BRIEF Section 2)
  - `NationalityCluster` (enum, 7 values per BRIEF)
  - `IncomeTier` (enum, 5 values)
  - `Emirate` (enum, 4 values: `dubai`, `abu_dhabi`, `sharjah`, `northern_emirates`)
  - `ResidencyLength` (enum, 5 values)
  - `Agent` (id, demographic fields, language profile, narrative persona text, behavioral notes — all typed)
  - `Brief` (mode: `reaction` | `generate`, campaign_text or goal_text, target_segments optional, language_constraints optional, brand_context optional)
  - `RunStatus` (enum: `pending`, `running`, `complete`, `failed`)
  - `Run` (id, brief, status, created_at, completed_at, total_cost_usd, stage_outputs)
  - `AgentReaction` (agent_id, idea_id, reaction_text, sentiment_score -1.0 to 1.0, action_likelihood 0.0 to 1.0, segment_tags)
  - Stage-specific output models (one per stage; can be added incrementally but stub them now)
- `backend/src/uae_sim/db.py` — async SQLite setup using `aiosqlite`. Schema:
  - `agents` table (mirrors Agent model)
  - `runs` table (id, brief_json, status, timestamps, total_cost)
  - `run_events` table (run_id, stage, event_type, payload_json, ts) — append-only log
  - `reactions` table (run_id, stage, agent_id, idea_id, reaction_json)
  - DB initialization function `init_db()` that creates schema if absent
- `backend/src/uae_sim/llm.py` — STUB ONLY. Class skeleton with method signatures:
  - `async def call_sonnet(messages, max_tokens=2048) -> dict`
  - `async def call_haiku(messages, max_tokens=1024) -> dict`
  - `async def call_with_web_search(query, ...) -> dict`
  - Bodies raise `NotImplementedError` for now; we wire actual API calls in Step 4

### Definition of done
- `uv run python -c "from uae_sim.models import Agent, Brief, Run; print('models ok')"` works
- `uv run python -c "from uae_sim.db import init_db; import asyncio; asyncio.run(init_db()); print('db ok')"` creates a SQLite file at `backend/data/sim.db` with all tables
- All Pydantic models have type-checked fields, no `Any` unless commented
- `.env.example` updated if new keys were added

### Manual test
```bash
cd ~/projects/uae-sim/backend
uv run python -c "from uae_sim.models import Agent, Brief, Run; print('models ok')"
uv run python -c "from uae_sim.db import init_db; import asyncio; asyncio.run(init_db()); print('db ok')"
sqlite3 data/sim.db ".schema"
```

Expected: model + db lines print "ok". The schema dump shows all four tables with correct columns.

### Gate
Step Complete summary. **STOP.** Wait for confirmation.

---

## Step 2 — Static UAE knowledge base

### Goal
Author the YAML files that encode UAE-specific demographic, linguistic, and insurance behavioral knowledge. This is the shared "world" all agents inhabit.

### Why this step exists
Agent fidelity comes from the knowledge they're seeded with, not from clever prompting. We invest in the knowledge base now so every later step inherits accuracy.

### Deliverables
- `backend/src/uae_sim/knowledge/uae_demographics.yaml` — population proportions by nationality cluster, by emirate, by income tier, joint-distribution hints (e.g., "Filipino + Sharjah is overrepresented vs. Filipino + Abu Dhabi")
- `backend/src/uae_sim/knowledge/insurance_buyer_archetypes.yaml` — for each of 6 archetypes: typical demographic skew, decision drivers, common objections, channel preferences, average research depth, who they trust
- `backend/src/uae_sim/knowledge/language_groups.yaml` — for each of 6 language groups: cultural register notes (formal/informal/familiar), typical demographic overlap, media consumption patterns, influencer-receptivity notes, things that DO NOT translate (humor, idioms)
- `backend/src/uae_sim/knowledge/nationality_clusters.yaml` — for each of 7 clusters: typical insurance-buying behavior, public-sharing comfort level (low/medium/high), preferred decision channels, key cultural sensitivities, intra-cluster variation notes
- `backend/src/uae_sim/knowledge/world_state.py` — function stub `async def fetch_world_state(brief: Brief) -> WorldState` that will (in Step 4) call Claude with web search. For now, returns a hardcoded `WorldState` object with placeholder fields (`current_news_summary`, `cultural_moment`, `category_signals`, `recent_competitor_activity`)
- `backend/src/uae_sim/knowledge/__init__.py` — loader function `load_knowledge() -> KnowledgeBase` that reads all YAML files into Pydantic models

**Important:** The knowledge files are AUTHORED by you (Claude Code), drawing on general knowledge of UAE demographics. Be honest: if a fact is uncertain, mark it `confidence: medium` or `confidence: low`. The user is a UAE marketing expert and will review and correct these files.

### Definition of done
- All four YAML files parse cleanly
- All knowledge has at least minimum fields per the spec above
- `load_knowledge()` returns populated objects without errors
- A "REVIEW NEEDED" comment block at the top of each YAML lists the most uncertain claims for human review

### Manual test
```bash
cd ~/projects/uae-sim/backend
uv run python -c "from uae_sim.knowledge import load_knowledge; kb = load_knowledge(); print(f'loaded: {len(kb.archetypes)} archetypes, {len(kb.languages)} langs, {len(kb.nationalities)} nationalities')"
```

Expected: prints "loaded: 6 archetypes, 6 langs, 7 nationalities". User then reviews YAML files manually and may request edits before proceeding.

### Gate
Step Complete summary, with **explicit notice that the user should read each YAML file before confirming.** This is the moment domain expertise enters the system. **STOP.** Wait for confirmation (which may come with edits).

---

## Step 3 — Agent population sampler

### Goal
Generate ~200 synthetic agents whose joint distribution reflects real UAE insurance-buyer demographics. Each agent has a structured profile + a narrative persona blob.

### Why this step exists
Stereotyped agents = stereotyped predictions. Statistical sampling from the knowledge base is what makes the population genuinely representative.

### Deliverables
- `backend/src/uae_sim/agents/sampler.py`:
  - `def sample_agents(n: int = 200) -> list[Agent]` — draws agents from the joint distribution defined in `uae_demographics.yaml`. Uses weighted sampling: nationality first, then conditional emirate, conditional income tier, conditional residency length, conditional archetype, conditional language profile.
  - Distribution logic must respect real UAE proportions (e.g., ~35% Indian, ~11% Emirati, etc.). Specific weights live in YAML, not code.
- `backend/src/uae_sim/agents/persona.py`:
  - `async def render_persona(structured: Agent, kb: KnowledgeBase) -> str` — uses Sonnet (with prompt caching for shared knowledge context) to generate a 200-300-word first-person persona blob describing this agent's life, current concerns, attitude toward insurance, and media habits. Stored in `Agent.narrative`.
  - Prompt template lives in `prompts/persona.yaml`.
- `backend/src/uae_sim/agents/seed_db.py` (CLI script):
  - `uv run python -m uae_sim.agents.seed_db --n 200` — samples agents, renders personas (parallel, max 5 concurrent Sonnet calls), inserts into DB
  - Idempotency: if 200 agents already exist, asks confirmation before re-running
- Note this is the **first step that makes real LLM calls**, so this is also where we test the LLM client. The `llm.py` stubs become real here.

### Definition of done
- `llm.py` has working async methods for Sonnet and Haiku with retry/backoff/timeout/logging
- After running the seed script, the `agents` table has 200 rows
- A spot check of 5 random agents shows: distinct narratives, demographically coherent (no impossible combos), language profiles that fit nationality patterns
- Seeding cost is logged and reasonable (~$0.50-1.50)

### Manual test
```bash
cd ~/projects/uae-sim/backend
uv run python -m uae_sim.agents.seed_db --n 200

# Then inspect:
sqlite3 data/sim.db "SELECT COUNT(*) FROM agents;"
sqlite3 data/sim.db "SELECT nationality, COUNT(*) FROM agents GROUP BY nationality ORDER BY COUNT(*) DESC;"
sqlite3 data/sim.db "SELECT primary_language, COUNT(*) FROM agents GROUP BY primary_language;"
uv run python -c "
import asyncio, aiosqlite, json
async def main():
    async with aiosqlite.connect('data/sim.db') as db:
        async with db.execute('SELECT narrative FROM agents ORDER BY RANDOM() LIMIT 3') as cur:
            async for row in cur: print(row[0], '\n---\n')
asyncio.run(main())
"
```

Expected: 200 agents. Distribution roughly matches UAE proportions (the user will eyeball this). Three random narratives read like distinct, plausible UAE residents.

### Gate
Step Complete summary, including the distribution table from the SQL query and a representative narrative sample. **STOP.** Wait for confirmation.

---

## Step 4 — Single-agent reaction (the smallest testable unit)

### Goal
Build the function that asks ONE agent to react to ONE stimulus, end-to-end. Before any pipeline stages, prove this primitive works well.

### Why this step exists
The entire engine reduces to "agent reacts to stimulus." If this is wrong, everything built on top is wrong. We isolate and validate it.

### Deliverables
- `backend/src/uae_sim/prompts/agent_reaction.yaml` — prompt template that takes a persona, a stimulus (campaign or offer text), an optional world-state, and asks for: a 100-word reaction, a sentiment score (-1.0 to 1.0), an action likelihood (0.0 to 1.0), and 2-3 segment tags
- `backend/src/uae_sim/agents/reaction.py`:
  - `async def get_agent_reaction(agent: Agent, stimulus: str, world_state: WorldState | None = None) -> AgentReaction`
  - Uses Haiku (this is a high-volume bounded task)
  - Returns structured AgentReaction model
- A small CLI test script: `uv run python -m uae_sim.agents.reaction_test --stimulus "Share your pet, win a Mercedes — Insurance Co." --n 5`
  - Picks 5 random agents, runs reactions in parallel, prints them

### Definition of done
- Reactions are diverse across agents (no homogenization)
- Sentiment scores show meaningful spread (not all clustered around 0.5)
- Reactions reference the agent's specific demographic and language profile naturally
- Per-call cost is logged and tiny (<$0.01 per reaction)

### Manual test
Run the CLI test with at least 3 different stimuli:

```bash
cd ~/projects/uae-sim/backend

# Pet campaign
uv run python -m uae_sim.agents.reaction_test --stimulus "Insurance Co. campaign: Share a photo of your pet on Instagram with #InsuredAndLoved and win a Mercedes." --n 5

# UGC review offer
uv run python -m uae_sim.agents.reaction_test --stimulus "Insurance Co. offers existing customers 100 AED credit for posting a 30-second video review on TikTok." --n 5

# Bland baseline
uv run python -m uae_sim.agents.reaction_test --stimulus "Insurance Co. has reduced motor insurance prices by 5%." --n 5
```

Expected: outputs feel real. Different agents react differently. Pet-campaign reactions show the cultural variance you'd expect (e.g., Emirati agents skeptical of public sharing; Filipino nurse engaged; high-income Western expat indifferent to a Mercedes).

### Gate
Step Complete summary with sample outputs from all three stimuli. **STOP.** This is a critical gate — if reactions feel off, we tune the prompt before proceeding. Wait for confirmation.

---

## Step 5 — Stage 2: Adversarial gauntlet

### Goal
Build the first real pipeline stage. Given a campaign idea, run it past a panel of demographic critic agents who try to break it.

### Why this step exists
This is the simplest of the three game-theory mechanisms. Building it first lets us verify the pipeline scaffolding works before tackling the more expensive stages.

### Deliverables
- `backend/src/uae_sim/prompts/critic.yaml` — prompt for a critic agent. Takes a persona + an idea; output: 2-3 strongest objections, a "would survive contact with this audience?" boolean, optional cultural mismatch flags
- `backend/src/uae_sim/pipeline/stage2_adversarial.py`:
  - `async def run_adversarial(idea: str, kb: KnowledgeBase, agents: list[Agent], world_state: WorldState) -> AdversarialResult`
  - Selects 8-12 critic agents that maximally cover the segment space (one per nationality cluster + diversity by language and archetype)
  - Runs critics in parallel (Haiku, max 20 concurrent)
  - Aggregates: each idea gets a survival count, a list of objections, a list of cultural-mismatch flags
- `backend/src/uae_sim/pipeline/runner.py` — minimal pipeline runner that can execute Stage 2 in isolation. Logs all events to `run_events` table.

### Definition of done
- Stage 2 completes for one idea in <60s
- Aggregate output is structured, readable, and demographically diverse
- Run logged to DB with full event trail
- Cost per Stage 2 run is logged and within budget (~$0.10-0.30)

### Manual test
```bash
cd ~/projects/uae-sim/backend
uv run python -m uae_sim.pipeline.runner --stage 2 --idea "Share your pet photo with #InsuredAndLoved to win a Mercedes."
```

Expected: 8-12 critic outputs, structured summary at end ("4/12 say this would survive; main objections: tone-deaf for working-class agents, dog imagery sensitive for some Emirati audiences, Mercedes prize feels off-brand for an insurance company"). User reads and judges plausibility.

### Gate
Step Complete summary with the adversarial output. **STOP.** Wait for confirmation.

---

## Step 6 — Stage 3: Stakes test

### Goal
Build the preference-revelation stage. Force agents to make trade-offs that surface real preferences vs. polite agreement.

### Why this step exists
This is the *most important* mechanism for fighting hallucination. If we can't get this right, the whole engine produces "everyone likes everything" mush.

### Deliverables
- `backend/src/uae_sim/prompts/stakes.yaml` — prompt that presents an agent with a *list* of ideas (3-7) and forces allocation:
  - Attention stake: "Of these N ideas, which ONE would actually catch your eye scrolling? Pick exactly one."
  - Money stake (where applicable): "If each cost 50 AED to engage with, which would you pay for? Max 1."
  - Social stake: "Pick exactly TWO you'd share with a friend; the rest, you wouldn't."
  - Action stake: "Pick the ONE you'd click right now if you saw it."
- `backend/src/uae_sim/pipeline/stage3_stakes.py`:
  - `async def run_stakes(ideas: list[str], kb: KnowledgeBase, agents: list[Agent], world_state: WorldState, sample_size: int = 100) -> StakesResult`
  - Samples ~100 agents stratified by nationality + archetype
  - Each agent runs all 4 stake tests on the idea list, in a single Haiku call (cost-efficient)
  - Aggregates per-idea win-rates per stake type, segmented
- Update `pipeline/runner.py` to support running Stage 3 standalone or after Stage 2

### Definition of done
- Stakes produces clear winners and clear losers (no flat distributions)
- Per-segment breakdowns visibly differ (e.g., the idea Emiratis pick is not the idea Filipinos pick)
- Cost per Stage 3 run within budget (~$0.50-1.50)

### Manual test
```bash
cd ~/projects/uae-sim/backend
uv run python -m uae_sim.pipeline.runner --stage 3 --ideas-file test_ideas.yaml
```

Where `test_ideas.yaml` contains 5 hand-written ideas (some clearly bad, some clearly good, to verify the system can tell them apart).

Expected: Output ranks the ideas by each stake type, segmented by nationality and archetype. The "obviously bad" hand-written idea ranks low. The "clearly strong" idea ranks high. If the rankings are flat or counterintuitive, we tune.

### Gate
Step Complete summary with the rank tables. **STOP.** Wait for confirmation. This is the make-or-break step for the engine — spend time here.

---

## Step 6.5 — Inserted: Community model and per-community sampling

**Inserted out-of-band between Steps 6 and 7.** Subsequent step numbers are
unchanged.

### Goal
Introduce the **Community** entity into the data model: a named, filterable
specification of agents that briefs run against. The existing default
population becomes the "Default UAE Insurance Buyers" community. Future runs
can target custom communities (e.g., "Dubai Filipino Insurance Shoppers").

### Status
**Complete.** Migration runs idempotently; default community auto-seeded;
existing 200 agents reassigned; sampler honours `CommunityFilters`; CLI
verbs (`list` / `create` / `show` / `delete`) wired up; runner + API accept
`--community-id` / `community_id` and persist it on `runs`. See the
inserted-step plan for the full deliverable list.

### Definition of done
- DB migrates cleanly from the prior schema (no data loss; auto backup
  written before structural ALTERs)
- Default community exists and owns all 200 existing agents
- `uv run python -m uae_sim.communities.cli create --filters-file <yaml>`
  creates a custom community
- Stage 2/3/4/full runs accept `--community-id` and write that id onto the
  `runs` row
- Default-community runs reproduce prior behaviour (no regressions)
- API exposes `GET/POST/DELETE /api/communities` for the future UI

### After Step 6.5
Resume the original plan at **Step 7 (Equilibrium simulation)** — already
implemented in earlier session, no additional work required there.

---

## Step 7 — Stage 4: Equilibrium simulation

### Goal
Build the social network simulation: top ideas dropped into a small graph of agents who influence each other across multiple rounds.

### Why this step exists
This is the most expensive but also the highest-fidelity stage. It catches ideas that "win on first impression but die on contact with social reality."

### Deliverables
- `backend/src/uae_sim/agents/network.py`:
  - `def build_social_network(agents: list[Agent], size: int = 50) -> nx.Graph` — uses `networkx`. Builds a graph where edges represent realistic UAE social ties: same emirate + same language + same archetype = high probability of connection; cross-language ties rare; cross-emirate ties rare unless workplace-implied. Adds `networkx` to deps.
- `backend/src/uae_sim/prompts/equilibrium.yaml` — prompt for one round: agent sees the idea + their neighbors' last-round reactions, and updates their position
- `backend/src/uae_sim/pipeline/stage4_equilibrium.py`:
  - `async def run_equilibrium(ideas: list[str], kb: KnowledgeBase, agents: list[Agent], world_state: WorldState, rounds: int = 4) -> EquilibriumResult`
  - For each idea: sample 50 agents, build network, run 4 rounds where each agent reacts → observes neighbors → updates
  - Tracks: sentiment trajectory across rounds, polarization metrics, "amplifier vs killer" segments
- Update runner to support Stage 4

### Definition of done
- Equilibrium runs in <5 minutes for 3 ideas × 50 agents × 4 rounds
- Trajectories are non-trivial — some ideas grow, some decay, some polarize
- Polarization data is segment-aware (e.g., "polarizes Emirati vs Filipino")
- Cost per Stage 4 run within budget (~$1.50-3.00)

### Manual test
```bash
cd ~/projects/uae-sim/backend
uv run python -m uae_sim.pipeline.runner --stage 4 --ideas-file test_ideas.yaml --top-n 3
```

Expected: For each of 3 top ideas, output shows round-by-round sentiment evolution by segment, plus a verdict ("stable acceptance", "viral but polarizing", "fades after round 2", etc.).

### Gate
Step Complete summary with trajectory tables. **STOP.** Wait for confirmation.

---

## Step 8 — Stage 5: Synthesis report

### Goal
Build the final synthesis stage that reads all stage outputs and produces the user-facing report.

### Why this step exists
The engine produces a lot of structured data. The synthesis is what turns that into actionable insight.

### Deliverables
- `backend/src/uae_sim/prompts/synthesis.yaml` — Sonnet prompt that reads: world_state, stage 2/3/4 results, original brief — and produces: ranked ideas, per-segment heat map data, key insights, confidence band, things to watch out for
- `backend/src/uae_sim/pipeline/stage5_synthesis.py`:
  - `async def run_synthesis(brief: Brief, stage_outputs: dict, kb: KnowledgeBase) -> SynthesisReport`
  - Output is structured JSON (for the frontend) AND a Markdown report (human-readable, saved to `data/runs/{run_id}/report.md`)
- Update runner: `uv run python -m uae_sim.pipeline.runner --full --brief-file brief.yaml` runs stages 2-5 end-to-end (reaction mode) or 1-5 (generate mode, after Step 9 adds Stage 1)

### Definition of done
- Synthesis report reads like a senior strategist wrote it (not a robot)
- Per-segment data is structured for direct frontend consumption
- Markdown report is shareable as-is

### Manual test
```bash
cd ~/projects/uae-sim/backend
uv run python -m uae_sim.pipeline.runner --full --brief-file briefs/pet_campaign.yaml
cat data/runs/<run_id>/report.md
```

Expected: a polished, segment-aware, opinionated report. User judges whether they'd hand this to a CMO.

### Gate
Step Complete summary with the full Markdown report inline. **STOP.** Wait for confirmation.

---

## Step 9 — Stage 1: Idea generator (generate mode)

### Goal
Add the upstream idea-generation stage so the system can run in generate mode (goal → ideas → ranked recommendations).

### Why this step exists
Reaction mode is more validated — we test it first. Generate mode is built on top once we trust the engine.

### Deliverables
- `backend/src/uae_sim/prompts/generator.yaml` — Sonnet prompt: takes a marketing goal + brand context + target segments + world state, produces 20-30 varied candidate ideas
- `backend/src/uae_sim/pipeline/stage1_generate.py`:
  - `async def run_generate(brief: Brief, kb: KnowledgeBase, world_state: WorldState) -> list[GeneratedIdea]`
- Runner now supports `--full` in generate mode
- Add `world_state.py` real implementation: web-search-enabled call to Anthropic that fetches current UAE news + insurance category signals

### Definition of done
- Generated ideas are varied (not 30 variations of the same idea)
- Generated ideas reflect the world-state context (e.g., if there's a recent UAE insurance news cycle, ideas reference it)
- World-state fetching works and stays under 30 seconds

### Manual test
```bash
cd ~/projects/uae-sim/backend
uv run python -m uae_sim.pipeline.runner --full --brief-file briefs/generate_mode_test.yaml
```

Expected: full generate-mode run completes in <15min, costs <$5, produces a final report.

### Gate
Step Complete summary. **STOP.** Wait for confirmation. **At this point the entire backend engine is functional.**

---

## Step 10 — FastAPI server + SSE

### Goal
Wrap the pipeline in an HTTP server so the frontend can drive it.

### Why this step exists
Until now everything's been CLI. Now we make it serveable.

### Deliverables
- `backend/src/uae_sim/api/server.py` — FastAPI app, CORS for localhost:3000
- `backend/src/uae_sim/api/routes.py`:
  - `POST /briefs` — submit a brief, returns run_id, kicks off background pipeline task
  - `GET /runs/{id}` — current run status + report if complete
  - `GET /runs/{id}/events` — SSE stream of pipeline events as stages complete
  - `GET /agents/{id}` — agent details for the inspector view
  - `GET /agents/segments` — aggregated segment data for the grid view
- Run script: `uv run uvicorn uae_sim.api.server:app --reload`

### Definition of done
- Server boots on port 8000
- POSTing a brief returns a run_id immediately and the run executes in the background
- SSE stream emits events as each stage completes
- Health check endpoint at `/health`

### Manual test
```bash
# Terminal 1
cd ~/projects/uae-sim/backend
uv run uvicorn uae_sim.api.server:app --reload

# Terminal 2
curl http://localhost:8000/health
curl -X POST http://localhost:8000/briefs -H "Content-Type: application/json" -d @briefs/pet_campaign.json
# note the run_id, then:
curl -N http://localhost:8000/runs/{run_id}/events
```

Expected: events stream as stages complete; final report retrievable.

### Gate
Step Complete summary. **STOP.** Wait for confirmation.

---

## Step 11 — Frontend: brief input, progress feed, results views

### Goal
Build the React UI: submit a brief, watch progress, view results on UAE map + segment grid.

### Why this step exists
Visual segment differences are easier to read than Markdown tables. Even for in-house use, the grid and map speed up "does this prediction feel right?" judgment by an order of magnitude.

### Deliverables
- `frontend/src/app/page.tsx` — landing page with `BriefForm`
  - Mode selector (reaction / generate)
  - Campaign text or goal text
  - Optional: target segment filters, language constraints, brand context
- `frontend/src/app/runs/[id]/page.tsx` — run page with three sections:
  - `ProgressFeed` (SSE-driven, shows current stage + percent complete + estimated cost so far)
  - `UAEMap` (D3 + SVG, fills emirates by aggregate sentiment, click = segment breakdown)
  - `SegmentGrid` (sortable table: rows = nationality, cols = archetype, cells = predicted reception score with color coding)
- `frontend/src/app/runs/page.tsx` — index of all past runs (date, brief summary, status, cost, accuracy verdict if recorded)
- `frontend/src/components/AgentInspector.tsx` — modal showing agent persona + their specific reaction
- `frontend/src/lib/api.ts` + `lib/sse.ts`
- `frontend/src/data/uae-emirates.json` — topojson of UAE emirates (or a hand-authored stylized SVG with 4 emirate paths if topojson is too heavy)
- Tailwind styling — clean, professional, no flourishes

### Definition of done
- User can submit a brief from the UI
- Progress feed updates live as the pipeline runs, including cumulative cost
- After completion, map and grid render with real data
- Past runs index is accessible at `/runs`
- Clicking any cell, emirate, or agent opens an inspector with detail

### Manual test
With backend running:
1. Visit http://localhost:3000
2. Submit a pet campaign brief
3. Watch progress feed update through all stages
4. Verify map fills with color when complete
5. Click an emirate → see segment breakdown
6. Click a grid cell → see sample agents + reactions
7. Visit `/runs` → see this run + past runs in the list

### Gate
Step Complete summary. **STOP.** Wait for confirmation.

---

## Step 12 — Introspection mode + validation hooks

### Goal
Make the *reasoning* behind every recommendation visible in the UI, and add the structure for recording real campaign outcomes against past predictions.

### Why this step exists
For an in-house tool, "trust the AI" is not a viable operating mode. The user must be able to audit *why* a recommendation surfaced — which agents objected, who staked attention/money on what, how the idea evolved during equilibrium — and must be able to log "what actually happened" later to grade the system's accuracy honestly.

### Deliverables

**Backend additions:**
- `backend/src/uae_sim/api/routes.py` — new endpoints:
  - `GET /runs/{id}/introspect/{idea_id}` — returns full reasoning trail for one idea: critic outputs, stakes votes per agent, equilibrium round-by-round trajectory, sampled agent reactions
  - `POST /runs/{id}/outcomes` — record real-world outcome JSON against a past prediction (free-form for now: `{"campaign_ran": true, "actual_engagement": "...", "notes": "..."}`)
  - `GET /runs/{id}/outcomes` — retrieve recorded outcomes
- `backend/src/uae_sim/db.py` — ensure `real_outcomes` table exists (should have been created in Step 1; verify and document the schema explicitly here)

**Frontend additions:**
- `frontend/src/components/IdeaIntrospector.tsx` — drill-down panel for one idea:
  - Tab 1: critic objections (grouped by demographic critic)
  - Tab 2: stakes results (heatmap by segment, per stake type)
  - Tab 3: equilibrium trajectory (line chart of sentiment over rounds, segmented by nationality)
  - Tab 4: representative agent reactions (sample of 5-10 agents, full persona + reaction visible)
- `frontend/src/components/OutcomeLogger.tsx` — form to record real-world outcomes against any past run idea (free text + structured fields for engagement metrics, lift estimates, surprise notes)
- `frontend/src/app/runs/[id]/page.tsx` — add "Inspect" button to every recommendation in the synthesis report; clicking opens `IdeaIntrospector`. Add "Log outcome" button to every past run idea; opens `OutcomeLogger`.
- `frontend/src/app/runs/page.tsx` — add a column showing "Outcome logged?" yes/no, and "Verdict" if the user recorded one (free-form for v1: thumbs up/down/mixed/unknown)

### Definition of done
- For any past run, the user can drill into any final recommendation and see the underlying reasoning across all 4 tabs
- The user can log a real-world outcome against any past idea, and that outcome persists in DB and shows on the runs index
- Empty/unverified states render cleanly (most past runs won't have outcomes logged)
- Every recommendation in every report has a working "Inspect" button

### Manual test
1. Run a full pipeline (reuse the run from Step 11)
2. On the run results page, click "Inspect" on the top-ranked recommendation
3. Verify all 4 tabs populate: critics, stakes, equilibrium, sample reactions
4. Click "Log outcome" on the same idea, fill in: `{"campaign_ran": false, "notes": "test entry"}`, submit
5. Visit `/runs` index → verify the outcome appears in that row
6. Reload the run page → verify the logged outcome persists

### Gate
Step Complete summary. **STOP.** Wait for confirmation.

**v1 is now feature-complete.** Use it for several real briefs over the coming weeks. Log real outcomes when campaigns actually run. The accuracy data accumulates passively.

---

## After Step 12

The v1 prototype is complete. The user runs it through several real briefs, validates predictions against domain knowledge, and identifies what to improve in v2.

Do not start v2 work without an explicit new brief. v1 is done when the user says it's done.

---

## End of build plan
# Shory Simulator — Frontend Integration Prompt for Claude Code

You are integrating a finished, design-approved HTML/React mockup into the existing Next.js codebase at `frontend/`. The mockup lives outside this repo and uses inline JSX + global window-scoped components; **your job is to port the visual design (markup, classes, tokens, viz components) into proper Next.js + Tailwind/CSS Modules while preserving the existing data layer, SSE streaming, and routing.**

Do not redesign anything. Do not invent new screens. Do not rebuild the API client. The design system is final.

---

## What you're given

- **Existing app:** `frontend/` — Next.js 16 App Router, React 19, Tailwind v4, with three routes (`/`, `/runs`, `/runs/[id]`), an SSE helper (`lib/sse.ts`), and an API client (`lib/api.ts`).
- **New design system:** Shory Simulator design tokens in `frontend/src/styles/tokens.css` (copy from the mockup project's `tokens.css`). Source of truth for colors, type, spacing, radii, shadows, motion. CSS variables prefixed with `--bg`, `--ink`, `--accent`, `--font-*`, `--s-*`, `--r-*`, `--sh-*`, `--dur-*`, etc. **Do not rename or fork these tokens.**
- **Mockup files** (read-only references, not to be shipped as-is):
  - `Shory Simulator.html` — entry, route switcher, Tweaks wiring
  - `app.css` — app shell, sidebar, topbar, cards, buttons, chips, pills
  - `shell.jsx` — `Sidebar`, `Topbar`, `StatusPill`, `Icon`
  - `brief.jsx` — `Brief` (new-brief composer)
  - `runs.jsx` — `Runs` (index table)
  - `run-detail.jsx` — `RunDetail`, `Verdict`, `StakeRadar`, `PipelineStrip`, `Heatmap`, `UAEMap`, `AgentDrawer`, `Insights`
  - `data.jsx` — placeholder data shapes (ignore — use the live API)

---

## Architecture decisions

1. **Tokens as global CSS.** Import `tokens.css` once at the root layout (`app/layout.tsx`). Every color, font, radius, shadow, motion value referenced in the mockup is a `var(--…)` from this file — keep it that way.
2. **Per-component CSS Modules** (`Verdict.module.css`, `Heatmap.module.css`, etc.) — not Tailwind. The mockup styles are dense, custom, and grid-heavy; CSS Modules port cleanly. Keep `app.css` rules (`.btn`, `.chip`, `.card`, `.pill`, `.eyebrow`, `.tnum`, `.scroll`, `.sb-*`, `.topbar`, `.crumbs`, `.fld`, `.fld-label`, `.input`, `.textarea`) as **global** in `app/globals.css` since they're shared primitives.
3. **No `window.SIM`.** All data comes from `lib/api.ts` and the SSE stream. Replace every `window.SIM.*` reference with the corresponding typed data from `RunDetail`, `Stage3Payload`, `RankedIdea`, `AgentSummary`, etc.
4. **Replace the existing layout chrome.** The current `Header.tsx` becomes a sidebar + topbar (port from `shell.jsx`). The full app frame moves into `app/layout.tsx`.

---

## File-by-file porting plan

### `app/layout.tsx`
- Import `./globals.css` and `../styles/tokens.css`.
- Replace `<Header />` with the new `<AppShell>` that renders the sidebar + topbar and slots `{children}` into `<main className="main">`.
- Remove Geist fonts. Use the Inter/JetBrains Mono stack already declared in `tokens.css`.

### `app/globals.css`
- Replace contents with the global rules from `app.css`: `.app`, `.sb-*`, `.main`, `.topbar`, `.crumbs`, `.page`, `.btn`, `.chip`, `.card`, `.pill`, `.eyebrow`, `.fld*`, `.input`, `.textarea`, `.tnum`, keyframes (`pulse`, `fadeIn`), and the `<input type="range">` styles.
- Keep `@import "tailwindcss";` only if you still need utilities for one-offs; otherwise drop it to enforce the design system.

### `components/AppShell.tsx` (new)
- Port `Sidebar` and `Topbar` from `shell.jsx`. Replace the recent-runs section with a real `useEffect` → `api.listRuns(3)`.
- Sidebar nav uses Next's `<Link>` and `usePathname()` for active state.
- Topbar reads `pathname` for breadcrumbs; right side keeps the theme toggle, real-LLM badge (from `api.health()`), and avatar.

### `components/StatusPill.tsx`, `Icon.tsx`
- Lift directly from `shell.jsx`. Type `status` as `"complete" | "running" | "failed" | "queued" | "valid" | "soft"`.

### `app/page.tsx` (Brief composer)
- Replace the existing JSX with the markup from `brief.jsx`'s `Brief` component.
- Keep all existing state (mode, campaign, goal, brand, segments, languages, topN, sampleSize, rounds, networkSize) and the `submit()` function.
- Replace inline Tailwind classes with the new `.card`, `.chip`, `.btn`, `.fld`, `.input`, `.textarea` classes.
- The pipeline-preview strip at the bottom is new — keep it.

### `app/runs/page.tsx` (Runs index)
- Port markup from `runs.jsx`. Keep the existing `api.listRuns(50)` call.
- Add the filter chip bar (All / Complete / Running / Failed / Mode / Date / Search) — wire to local state, no new API needed.
- Use the new table styles; preserve `<Link href={`/runs/${r.id}`}>` for row clicks.

### `app/runs/[id]/page.tsx` (Run detail)
- This is the biggest port. Keep the existing SSE plumbing (`useEffect` → `api.getRun` → `streamRun`) and `absorbEvents` exactly as-is.
- Replace the rendering with the layout from `run-detail.jsx`'s `RunDetail`:
  - `<RunHeader />` with breadcrumb, run id, status pill, brief, mode/sample/rounds/duration/cost meta, action buttons.
  - `<PipelineStrip events={events} />` — wire the five stage cards to real `events` data: stage status (complete/running/idle), per-stage `duration_s` and `cost_usd` from `stage_complete` payloads.
  - `<Verdict ranked={stage5.ranked_ideas} selected={selectedIdea} onSelect={setSelectedIdea} />` — the hero card. Compute the four mini stake bars from `stage3.by_stake[stake][idea_id]` (or whatever the live shape is — confirm against `Stage3Payload`).
  - `<StakeRadar idea={top} stage3={stage3} />` — derive the four points from the real stake shares for the selected idea, not random.
  - `<UAEMap scoreByEmirate={...} mapStyle={...} onSelect={openDrawer} />` — keep the existing `emirateScores` derivation (`stage3.by_emirate[emi][stake][idea]`).
  - `<Heatmap data={stage3.by_nationality_archetype} ideaId stake style onCell={openDrawer} />` — `style` comes from a tweak/preference. Replace `Math.random` with real values.
  - `<Insights insights={stage5.key_insights} watchOuts={stage5.watch_outs} />`.
  - `<AgentDrawer />` replaces the modal `AgentInspector`. Hook to the same `api.listAgents` + `api.getAgent` calls.
- Keep the markdown report `<details>` panel.

### `components/AgentDrawer.tsx`
- Port the right-side drawer from `run-detail.jsx`'s `AgentDrawer`.
- Replace placeholder agents with real `api.listAgents({ nationality, archetype, emirate, limit: 12 })` call (already exists in current `AgentInspector.tsx`).
- Replace the hard-coded persona narrative with `api.getAgent(id).narrative`.
- Replace the placeholder "How they vote" bars with real per-agent stake data if available; otherwise hide that block.

### Custom viz components
Each gets its own file under `components/viz/`:
- `Verdict.tsx`
- `StakeRadar.tsx` — pure SVG, takes `{ values: number[4] }`. No randomness.
- `PipelineStrip.tsx`
- `Heatmap.tsx` — three internal styles (`grid` / `ridgeline` / `smallmult`) selected via a `style` prop.
- `UAEMap.tsx` — three styles (`stylized` / `accurate` / `abstract`).
- `Insights.tsx`

### Theme + view preferences
- The mockup uses a `<TweaksPanel>` for theme + layout + heatmap/map style. **Do not ship the Tweaks panel in production.** Instead:
  - Persist `dark`, `layout`, `heatStyle`, `mapStyle` to `localStorage` under `shory.sim.prefs`.
  - Expose them in a small `Settings` dropdown in the topbar (gear icon → menu with three radio groups + dark toggle).
- Apply dark mode by toggling `data-theme="dark"` on `<html>` and the `.dark` class on `<body>` — `tokens.css` already has dark overrides.

---

## Concrete data wiring — do not skip

Every `window.SIM.rng(...)` call in the mockup is a placeholder. Replace as follows:

| Mockup placeholder | Real source |
|---|---|
| `RANKED` | `stage5.ranked_ideas` |
| Mini stake bars in `Verdict` | `stage3.by_stake[stake][idea_id]` (confirm shape) |
| `StakeRadar` 4 points | `stage3.by_stake[s][selectedIdea]` for each `s` |
| `Heatmap` cell value | `stage3.by_nationality_archetype[nat][arch][stake][idea]` |
| `UAEMap` emirate fill | `stage3.by_emirate[emi][stake][idea]` |
| Pipeline durations + costs | `events.filter(e => e.event_type === "stage_complete")` payloads |
| Confidence | `stage5.confidence` |
| Run header meta (sample, rounds, duration, cost) | `RunDetail` + `stage5.duration_s`, `stage5.total_cost_usd` |
| `AgentDrawer` agent list | `api.listAgents(...)` |
| `AgentDrawer` narrative | `api.getAgent(id).narrative` |
| `RUNS_LIST` | `api.listRuns(50)` |

If a field doesn't exist on the API, **do not invent placeholder math** — show a skeleton/empty state instead and add a `// TODO:` comment.

---

## Acceptance checklist

- [ ] `npm run dev` builds with no TypeScript errors.
- [ ] No imports from `window.SIM`, `data.jsx`, or any mockup-only file.
- [ ] All three routes render with real API/SSE data.
- [ ] Live SSE updates the pipeline strip stage-by-stage; verdict and viz appear after `stage5_synthesis`.
- [ ] Selecting a different ranked idea re-renders heatmap, map, and stake radar.
- [ ] Switching the stake tab re-renders heatmap and map.
- [ ] Clicking a heatmap cell or an emirate opens the agent drawer with real agents.
- [ ] Dark mode persists across reloads.
- [ ] Heatmap and map style preferences persist across reloads.
- [ ] No console errors. No layout shift on initial paint.

## Out of scope

- New API endpoints.
- New screens (Population/Reports/Settings placeholders stay as `coming soon` empty states).
- Visual changes — the design is locked. If something looks off, screenshot and ask.

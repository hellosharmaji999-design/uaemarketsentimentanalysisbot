# Design Direction — Shory Simulator

Clean Apple-style: generous whitespace, restrained typography (SF Pro / Inter), subtle depth (1–2px hairline borders, soft shadows), neutral palette with one accent. Calm by default; data does the talking. No skeuomorphism, no gradients-as-decoration. Think Apple Numbers + Linear + Stripe Atlas.

## Product context

Shory Simulator is an internal tool for Shory (UAE insurance, HQ Al Maryah Island, Abu Dhabi) that runs synthetic-population simulations of marketing briefs across 200+ UAE buyer agents. The web app collects a campaign brief, runs a 5-stage AI pipeline (idea generation → reactions → adversarial critique → equilibrium simulation → synthesis), and visualizes results: agent map, reaction grid, sentiment trajectories, segment heatmaps, and idea rankings. Audience is marketing leadership and strategists — they need to *feel* the population reacting, not read tables.

## Palette

- Background: `#FAFAF7` (warm off-white) and pure `#FFFFFF` surfaces
- Ink: `#0A0A0A` primary, `#6B6B6B` secondary, `#A0A0A0` tertiary
- Accent: Shory red-orange (single accent, used sparingly for CTAs and live status)
- Semantic: muted green / amber / red for sentiment, never saturated
- Dark mode: `#0B0B0C` base, `#141416` surfaces, same accent

## Typography

- Display: SF Pro Display / Inter, tight tracking, 48–72px hero numbers
- Body: 15–16px, 1.55 line-height
- Tabular numerals everywhere data appears

## Motion + 3D (the differentiator)

The whole point is to make a simulated UAE population feel alive.

### 1. Three.js agent map (hero on run detail page)
- 200+ agent dots positioned on a stylized UAE map (7 emirates), softly extruded
- Each agent is an instanced mesh; color = sentiment, size = action_likelihood
- Camera gently orbits on idle; snaps to clusters on hover
- When a new reaction streams in (SSE), the dot pulses and emits a soft particle
- Stack: react-three-fiber + drei, postprocessing for subtle bloom + DOF

### 2. Reaction cascade (Stage 4 equilibrium)
- Force-directed network graph (d3-force or @react-three/fiber)
- Edges light up as opinions propagate round-by-round
- Scrubber timeline lets users replay rounds 1→N, with motion-interpolated node colors

### 3. Sentiment trajectory charts
- Stacked area chart per archetype over rounds, animated draw-in (Framer Motion path length)
- Small multiples grid: one sparkline per nationality cluster
- Use Visx or Recharts; never Chart.js (too generic)

### 4. Segment heatmap
- 7×6 grid (nationalities × archetypes), cell color = mean sentiment
- Hover lifts cell with spring physics, reveals quote from a representative agent

### 5. Idea ranking reveal
- Top-3 ideas presented as Apple-keynote-style cards that slide and stagger in
- Number badges count up (Framer Motion `useMotionValue`)
- Confidence bar fills with a spring, not linear

### 6. Live pipeline status
- Vertical 5-stage tracker. Active stage breathes (opacity 0.6→1 loop)
- Completed stages have a hairline checkmark draw animation

## Libraries to assume

- three.js + @react-three/fiber + @react-three/drei + @react-three/postprocessing
- framer-motion for all UI motion
- visx (preferred) or recharts for 2D charts
- d3-force for network layout
- lenis for smooth scroll on long synthesis report
- next.js app router, tailwind for layout primitives only (not for visual style)

## Interaction rules

- Every state change animates (200–400ms, ease-out-expo)
- Hover states are subtle: 1px border shift or 2% bg lift, never scale > 1.02
- Loading: skeletons match final layout exactly, with a slow shimmer
- Empty states get an illustration, never just text
- Numbers always count up on first reveal

## Components needed (priority order)

1. **BriefForm** — multi-step, autosaves, language constraint chips
2. **RunDetail hero** — Three.js agent map + live SSE event ticker
3. **ReactionGrid** — virtualized 200-card grid with filter chips
4. **EquilibriumNetwork** — animated force graph with round scrubber
5. **SynthesisReport** — long-form scroll with pinned ToC, animated chart insets
6. **RunsIndex** — table with sparkline columns, sortable, dense
7. **CommunityBuilder** — filter chips that show live population preview

## Constraints

- Must perform on a 2-year-old MacBook (instanced meshes, throttled SSE renders)
- All charts keyboard-navigable + screen-reader described (data tables behind)
- RTL-ready (Arabic) — flip layouts, mirror chart axes, but keep numbers LTR
- No emojis in UI
- No purple. No gradients. No glassmorphism.

## References

- Apple Numbers (chart restraint)
- Linear (motion polish, dense data)
- Stripe Atlas / Sigma (Apple-meets-fintech feel)
- Bruno Simon's portfolio (three.js, but dial down 80%)
- Vercel Observability dashboards (live streaming feel)

## Deliverable expectation

Replace the current bare frontend (BriefForm + runs index + run detail) with this design. Three.js map and at least 2 animated chart types in the first pass. Everything else can land iteratively.

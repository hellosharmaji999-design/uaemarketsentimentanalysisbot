# UAE Insurance Marketing Simulator

A synthetic-population simulator that predicts how UAE insurance buyers will react to marketing campaigns and offers, segmented by demographic, language, and behavior. Runs in **reaction mode** (test a given campaign) or **generate mode** (produce candidate ideas, simulate reception, return ranked winners). v1 is a single-user, locally-run prototype — see `BRIEF.md` for the full working contract and `BUILD_PLAN.md` for the step-by-step build sequence.

## Setup

Requires Python 3.11+, Node.js 18+, [uv](https://docs.astral.sh/uv/), and [pnpm](https://pnpm.io/).

Copy env template and fill in your Anthropic API key:

```bash
cp .env.example .env
# edit .env and set ANTHROPIC_API_KEY=...
```

Backend:

```bash
cd backend
uv sync
uv run python -c "import anthropic, fastapi, pydantic; print('backend ok')"
```

Frontend:

```bash
cd frontend
pnpm install
pnpm dev   # serves http://localhost:3000
```

"""Stage 3 — Stakes test (preference revelation under forced choice).

Strategy:
- Stratified sample of agents across (nationality, archetype) cells, capped at
  `sample_size` (default 100). Stratification preserves segment signal even
  when the input pool is skewed.
- Each agent makes ONE Haiku call seeing all ideas; the call returns four
  forced-choice picks (attention, money, social×2, action).
- Aggregate: per idea, compute share-of-pick within each stake type, both
  overall and per segment (nationality + archetype + emirate + income).

Returns a `StakesResult` (idea_id -> stake_type -> overall score) plus a
detail bundle (per-agent picks + per-segment breakdowns) for the runner / UI.
"""
from __future__ import annotations

import asyncio
import json
import random
import re
from collections import Counter, defaultdict
from typing import Iterable

from ..knowledge import KnowledgeBase, load_knowledge
from ..llm import LLMResponse, llm
from ..models import Agent, StakesResult, WorldState
from ..prompts import load_prompt


STAKE_TYPES = ("attention", "money", "social", "action")


# --- input shaping ------------------------------------------------------------


def normalise_ideas(ideas: list[dict | str]) -> list[dict]:
    """Accept ['text', ...] or [{'id': ..., 'text': ...}] and emit canonical dicts."""
    out: list[dict] = []
    for i, raw in enumerate(ideas):
        if isinstance(raw, str):
            out.append({"id": f"idea_{i + 1}", "text": raw})
        else:
            out.append({"id": str(raw.get("id") or f"idea_{i + 1}"), "text": str(raw["text"])})
    if not out:
        raise ValueError("Stakes test requires at least one idea")
    if not (1 <= len(out) <= 7):
        raise ValueError("Stakes test expects 1-7 ideas, got " + str(len(out)))
    return out


def _ideas_block(ideas: list[dict]) -> str:
    return "\n".join(f"- {i['id']} :: {i['text']}" for i in ideas)


def _world_context(world_state: WorldState | None) -> str:
    if world_state is None:
        return "(none provided)"
    parts: list[str] = []
    if world_state.current_news_summary:
        parts.append(f"News: {world_state.current_news_summary}")
    if world_state.cultural_moment:
        parts.append(f"Cultural moment: {world_state.cultural_moment}")
    if world_state.category_signals:
        parts.append("Category signals: " + "; ".join(world_state.category_signals))
    if world_state.recent_competitor_activity:
        parts.append("Competitor activity: " + "; ".join(world_state.recent_competitor_activity))
    return "\n".join(parts) if parts else "(none provided)"


def _format_user(
    agent: Agent, ideas: list[dict], world_state: WorldState | None, kb: KnowledgeBase
) -> str:
    template_doc = load_prompt("stakes")
    nat = kb.nationalities[agent.nationality.value]
    arch = kb.archetypes[agent.archetype.value]
    secondaries = (
        ", ".join(
            f"{s.language.value} ({s.proficiency.value})" for s in agent.language_profile.secondaries
        )
        or "none"
    )
    narrative = agent.narrative.strip() or "(no narrative on file)"
    return template_doc["user_template"].format(
        agent_id=agent.id,
        nationality=agent.nationality.value,
        nationality_name=nat.name,
        emirate=agent.emirate.value,
        income_tier=agent.income_tier.value,
        residency=agent.residency.value,
        archetype=agent.archetype.value,
        archetype_name=arch.name,
        primary_language=agent.language_profile.primary.value,
        secondary_languages=secondaries,
        narrative=narrative,
        world_context=_world_context(world_state),
        ideas_block=_ideas_block(ideas),
    )


# --- parsing ------------------------------------------------------------------


_JSON_RE = re.compile(r"\{.*\}", re.DOTALL)


def _parse_stakes_json(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```\s*$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        m = _JSON_RE.search(cleaned)
        if not m:
            raise ValueError(f"No JSON object in stakes output: {text!r}")
        return json.loads(m.group(0))


def _validate_picks(picks: dict, valid_ids: set[str]) -> dict:
    """Coerce and clean one agent's picks; drop ids not in the idea list."""
    a = picks.get("attention_pick")
    a = a if isinstance(a, str) and a in valid_ids else None
    m = picks.get("money_pick")
    m = m if isinstance(m, str) and m in valid_ids else None
    s = picks.get("social_picks") or []
    s = [x for x in s if isinstance(x, str) and x in valid_ids]
    # de-dupe while preserving order; cap at 2
    seen: set[str] = set()
    s_clean: list[str] = []
    for x in s:
        if x not in seen:
            seen.add(x)
            s_clean.append(x)
        if len(s_clean) == 2:
            break
    ac = picks.get("action_pick")
    ac = ac if isinstance(ac, str) and ac in valid_ids else None
    return {
        "attention_pick": a,
        "money_pick": m,
        "social_picks": s_clean,
        "action_pick": ac,
    }


# --- stratified sampling ------------------------------------------------------


def stratified_sample(
    agents: list[Agent], sample_size: int = 100, seed: int | None = None
) -> list[Agent]:
    """Sample agents stratified by (nationality, archetype) cell.

    Allocates each cell's slots in proportion to its share of the pool, with a
    minimum of 1 per non-empty cell so small segments still get heard.
    """
    if not agents:
        return []
    rng = random.Random(seed)
    if len(agents) <= sample_size:
        return list(agents)

    cells: dict[tuple[str, str], list[Agent]] = defaultdict(list)
    for a in agents:
        cells[(a.nationality.value, a.archetype.value)].append(a)

    n_cells = len(cells)
    # Floor 1 per cell, distribute the rest proportionally to cell size.
    base = {k: 1 for k in cells}
    remaining = sample_size - n_cells
    if remaining > 0:
        weights = {k: len(v) for k, v in cells.items()}
        total = sum(weights.values())
        # Largest-remainder allocation to avoid rounding bias.
        raw = {k: remaining * w / total for k, w in weights.items()}
        floors = {k: int(v) for k, v in raw.items()}
        leftover = remaining - sum(floors.values())
        order = sorted(raw.items(), key=lambda kv: raw[kv[0]] - floors[kv[0]], reverse=True)
        for i in range(leftover):
            floors[order[i % len(order)][0]] += 1
        for k in base:
            base[k] += floors.get(k, 0)

    out: list[Agent] = []
    for cell, count in base.items():
        pool = cells[cell]
        if count >= len(pool):
            out.extend(pool)
        else:
            out.extend(rng.sample(pool, count))
    return out[:sample_size]


# --- main entry point ---------------------------------------------------------


async def _stakes_one(
    agent: Agent, ideas: list[dict], world_state: WorldState | None, kb: KnowledgeBase
) -> tuple[Agent, dict, LLMResponse]:
    template_doc = load_prompt("stakes")
    user_msg = _format_user(agent, ideas, world_state, kb)
    response = await llm.call_haiku(
        messages=[{"role": "user", "content": user_msg}],
        max_tokens=int(template_doc.get("max_tokens", 350)),
        system=template_doc["system"],
    )
    valid_ids = {i["id"] for i in ideas}
    parsed = _validate_picks(_parse_stakes_json(response.text), valid_ids)
    return agent, parsed, response


async def run_stakes(
    ideas: list[dict | str],
    kb: KnowledgeBase | None,
    agents: list[Agent],
    world_state: WorldState | None = None,
    sample_size: int = 100,
    seed: int | None = None,
) -> tuple[StakesResult, dict, float]:
    """Run Stage 3 over an idea list.

    Returns:
        (StakesResult with overall idea -> stake_type -> share,
         detail bundle: per-agent picks, per-segment breakdowns,
         total_cost_usd)
    """
    canonical = normalise_ideas(ideas)
    knowledge = kb or load_knowledge()
    sample = stratified_sample(agents, sample_size=sample_size, seed=seed)
    if not sample:
        raise ValueError("No agents available for stakes test")

    results = await asyncio.gather(
        *(_stakes_one(a, canonical, world_state, knowledge) for a in sample)
    )

    # Counters for overall and per-segment shares.
    overall: dict[str, Counter[str]] = {st: Counter() for st in STAKE_TYPES}
    by_nat: dict[str, dict[str, Counter[str]]] = defaultdict(lambda: {st: Counter() for st in STAKE_TYPES})
    by_arch: dict[str, dict[str, Counter[str]]] = defaultdict(lambda: {st: Counter() for st in STAKE_TYPES})
    by_income: dict[str, dict[str, Counter[str]]] = defaultdict(lambda: {st: Counter() for st in STAKE_TYPES})
    by_emirate: dict[str, dict[str, Counter[str]]] = defaultdict(lambda: {st: Counter() for st in STAKE_TYPES})
    # 2-D grid for the segment table on the runs detail page.
    by_nat_arch: dict[str, dict[str, dict[str, Counter[str]]]] = defaultdict(
        lambda: defaultdict(lambda: {st: Counter() for st in STAKE_TYPES})
    )

    n_money_voters = 0  # money_pick can be None — denominator differs.
    n_social_voters = 0  # require both picks to count
    detail_rows: list[dict] = []
    total_cost = 0.0

    for agent, picks, resp in results:
        total_cost += resp.cost_usd
        nat = agent.nationality.value
        arch = agent.archetype.value
        inc = agent.income_tier.value
        emi = agent.emirate.value

        def _bump(stake: str, idea_id: str) -> None:
            overall[stake][idea_id] += 1
            by_nat[nat][stake][idea_id] += 1
            by_arch[arch][stake][idea_id] += 1
            by_income[inc][stake][idea_id] += 1
            by_emirate[emi][stake][idea_id] += 1
            by_nat_arch[nat][arch][stake][idea_id] += 1

        if picks["attention_pick"]:
            _bump("attention", picks["attention_pick"])
        if picks["money_pick"]:
            n_money_voters += 1
            _bump("money", picks["money_pick"])
        if len(picks["social_picks"]) == 2:
            n_social_voters += 1
            for sid in picks["social_picks"]:
                _bump("social", sid)
        if picks["action_pick"]:
            _bump("action", picks["action_pick"])

        detail_rows.append(
            {
                "agent_id": agent.id,
                "nationality": nat,
                "emirate": agent.emirate.value,
                "income_tier": inc,
                "archetype": arch,
                "primary_language": agent.language_profile.primary.value,
                "picks": picks,
                "cost_usd": resp.cost_usd,
                "mock": resp.mock,
            }
        )

    n = len(sample)
    denom = {
        "attention": n,
        "money": max(n_money_voters, 1),
        # social picks two per voter, so total picks = 2 * voters; share denominator stays voters
        # to keep "fraction of voters who picked X" semantics; an idea can score >1.0 only if every
        # voter picked it which is impossible (they pick TWO distinct ideas).
        "social": max(n_social_voters, 1),
        "action": n,
    }

    rankings: dict[str, dict[str, float]] = {i["id"]: {st: 0.0 for st in STAKE_TYPES} for i in canonical}
    for st in STAKE_TYPES:
        for idea_id, count in overall[st].items():
            rankings[idea_id][st] = round(count / denom[st], 4)

    def _segment_table(by_seg: dict[str, dict[str, Counter[str]]], seg_voter_n: dict[str, int]) -> dict:
        out: dict = {}
        for seg, st_counts in by_seg.items():
            out[seg] = {}
            for st in STAKE_TYPES:
                seg_n = seg_voter_n.get(seg, 0) or 1
                out[seg][st] = {
                    idea_id: round(cnt / seg_n, 4) for idea_id, cnt in st_counts[st].items()
                }
        return out

    # Per-segment voter counts (attention is "always picks one", so == size of cell)
    nat_n: dict[str, int] = Counter(a.nationality.value for a in sample)
    arch_n: dict[str, int] = Counter(a.archetype.value for a in sample)
    inc_n: dict[str, int] = Counter(a.income_tier.value for a in sample)
    emi_n: dict[str, int] = Counter(a.emirate.value for a in sample)

    # 2-D table: nationality -> archetype -> stake -> idea_id -> share.
    nat_arch_n: dict[str, dict[str, int]] = defaultdict(lambda: Counter())
    for a in sample:
        nat_arch_n[a.nationality.value][a.archetype.value] += 1
    by_nat_arch_table: dict[str, dict[str, dict[str, dict[str, float]]]] = {}
    for nat, arch_map in by_nat_arch.items():
        by_nat_arch_table[nat] = {}
        for arch, st_map in arch_map.items():
            cell_n = nat_arch_n[nat].get(arch, 0) or 1
            by_nat_arch_table[nat][arch] = {
                st: {iid: round(cnt / cell_n, 4) for iid, cnt in st_map[st].items()}
                for st in STAKE_TYPES
            }

    detail = {
        "ideas": canonical,
        "n_sampled": n,
        "n_money_voters": n_money_voters,
        "n_social_voters": n_social_voters,
        "by_nationality": _segment_table(by_nat, nat_n),
        "by_archetype": _segment_table(by_arch, arch_n),
        "by_income": _segment_table(by_income, inc_n),
        "by_emirate": _segment_table(by_emirate, emi_n),
        "by_nationality_archetype": by_nat_arch_table,
        "segment_voter_counts": {
            "by_nationality": dict(nat_n),
            "by_archetype": dict(arch_n),
            "by_income": dict(inc_n),
            "by_emirate": dict(emi_n),
        },
        "agent_picks": detail_rows,
    }

    return StakesResult(idea_rankings=rankings), detail, total_cost

"""Stage 5 — Synthesis.

Reads the brief, world state, and the *already-computed* outputs of Stages
2/3/4, hands them to Sonnet (or mock), and returns a structured
SynthesisReport plus a Markdown report ready to share.

The runner is responsible for chaining stages 2→3→4→5 and persisting the
final report.md to ``data/runs/<run_id>/report.md``.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from ..knowledge import KnowledgeBase, load_knowledge
from ..llm import LLMResponse, llm
from ..models import Brief, SynthesisReport, WorldState
from ..prompts import load_prompt


# --- prompt assembly ----------------------------------------------------------


def _world_state_block(ws: WorldState | None) -> str:
    if ws is None:
        return "(none provided)"
    parts: list[str] = []
    if ws.current_news_summary:
        parts.append(f"News: {ws.current_news_summary}")
    if ws.cultural_moment:
        parts.append(f"Cultural moment: {ws.cultural_moment}")
    if ws.category_signals:
        parts.append("Category signals: " + "; ".join(ws.category_signals))
    if ws.recent_competitor_activity:
        parts.append("Competitor activity: " + "; ".join(ws.recent_competitor_activity))
    return "\n".join(parts) if parts else "(none provided)"


def _ideas_block(ideas: list[dict]) -> str:
    return "\n".join(f"- {i['id']} :: {i['text']}" for i in ideas)


def _stage2_block(stage2: dict) -> str:
    """stage2 = {idea_id: {survival_count, total_critics, top_objections, top_flags}}."""
    if not stage2:
        return "(stage 2 not run)"
    lines: list[str] = []
    for idea_id, payload in stage2.items():
        lines.append(
            f"- {idea_id}: survival {payload['survival_count']}/{payload['total_critics']}"
        )
        for obj in payload.get("top_objections", [])[:3]:
            lines.append(f"    obj: {obj}")
        flags = payload.get("top_flags", {})
        if flags:
            lines.append(
                "    flags: "
                + ", ".join(f"{k}×{v}" for k, v in flags.items())
            )
    return "\n".join(lines)


def _stage3_block(stage3: dict) -> str:
    """stage3 = {ideas, rankings, by_nationality, by_archetype}."""
    if not stage3:
        return "(stage 3 not run)"
    lines = ["Overall share-of-pick:"]
    lines.append(f"  {'idea':<10} {'attention':>10} {'money':>9} {'social':>9} {'action':>9}")
    for idea in stage3["ideas"]:
        r = stage3["rankings"].get(idea["id"], {})
        lines.append(
            f"  {idea['id']:<10} "
            f"{r.get('attention', 0):>10.2f} "
            f"{r.get('money', 0):>9.2f} "
            f"{r.get('social', 0):>9.2f} "
            f"{r.get('action', 0):>9.2f}"
        )
    lines.append("")
    lines.append("Action share by nationality:")
    for nat, st_table in sorted(stage3.get("by_nationality", {}).items()):
        action = st_table.get("action", {})
        if action:
            top = max(action.items(), key=lambda kv: kv[1])
            lines.append(f"  {nat:<28} -> {top[0]} ({top[1]:.2f})")
    return "\n".join(lines)


def _stage4_block(stage4: list[dict]) -> str:
    """stage4 = list of detail dicts per idea."""
    if not stage4:
        return "(stage 4 not run)"
    lines: list[str] = []
    for d in stage4:
        idea = d["idea"]
        summaries = d["summaries"]
        first = summaries[0]
        last = summaries[-1]
        lines.append(
            f"- {idea['id']}: r1 mean={first['mean_sentiment']:+.2f} std={first['std_sentiment']:.2f}  "
            f"-> r{last['round']} mean={last['mean_sentiment']:+.2f} std={last['std_sentiment']:.2f}"
        )
        lines.append(f"    verdict: {d['verdict']}")
        lines.append(f"    amplifiers/killers: {d['amplifiers']}/{d['killers']}")
        nat_delta = d.get("nationality_delta_mean", {})
        if nat_delta:
            sorted_deltas = sorted(nat_delta.items(), key=lambda kv: -kv[1])
            top_pos = sorted_deltas[0]
            top_neg = sorted_deltas[-1]
            lines.append(
                f"    nationality delta range: {top_pos[0]} {top_pos[1]:+.2f} ... "
                f"{top_neg[0]} {top_neg[1]:+.2f}"
            )
    return "\n".join(lines)


def _format_user(
    brief: Brief,
    world_state: WorldState | None,
    ideas: list[dict],
    stage2: dict,
    stage3: dict,
    stage4: list[dict],
) -> str:
    template_doc = load_prompt("synthesis")
    return template_doc["user_template"].format(
        brief_mode=brief.mode.value,
        campaign_text=brief.campaign_text or "(none)",
        goal_text=brief.goal_text or "(none)",
        brand_context=brief.brand_context or "(none)",
        target_segments=", ".join(brief.target_segments or []) or "(none)",
        world_state_block=_world_state_block(world_state),
        ideas_block=_ideas_block(ideas),
        stage2_block=_stage2_block(stage2),
        stage3_block=_stage3_block(stage3),
        stage4_block=_stage4_block(stage4),
    )


# --- parsing ------------------------------------------------------------------


_JSON_RE = re.compile(r"\{.*\}", re.DOTALL)


def _parse_synthesis_json(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```\s*$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        m = _JSON_RE.search(cleaned)
        if not m:
            raise ValueError(f"No JSON object in synthesis output: {text!r}")
        return json.loads(m.group(0))


# --- main entry point ---------------------------------------------------------


async def run_synthesis(
    brief: Brief,
    ideas: list[dict],
    stage2: dict,
    stage3: dict,
    stage4: list[dict],
    world_state: WorldState | None = None,
    kb: KnowledgeBase | None = None,
) -> tuple[SynthesisReport, LLMResponse]:
    """Run the synthesis stage. Returns the structured report + LLM response."""
    knowledge = kb or load_knowledge()  # noqa: F841 — knowledge available for future use
    template_doc = load_prompt("synthesis")
    user_msg = _format_user(brief, world_state, ideas, stage2, stage3, stage4)

    response = await llm.call_sonnet(
        messages=[{"role": "user", "content": user_msg}],
        max_tokens=int(template_doc.get("max_tokens", 1800)),
        system=template_doc["system"],
    )
    parsed = _parse_synthesis_json(response.text)

    report = SynthesisReport(
        ranked_ideas=parsed.get("ranked_ideas", []),
        segment_heatmap=parsed.get("segment_heatmap", {}),
        key_insights=parsed.get("key_insights", []),
        confidence=str(parsed.get("confidence", "")),
        watch_outs=parsed.get("watch_outs", []),
        markdown_report=str(parsed.get("markdown_report", "")),
    )
    return report, response


# --- file persistence ---------------------------------------------------------


def save_report_markdown(run_id: str, report: SynthesisReport, data_dir: Path) -> Path:
    """Write report.md to data/runs/<run_id>/report.md and return the path."""
    out_dir = data_dir / "runs" / run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "report.md"
    path.write_text(report.markdown_report, encoding="utf-8")
    return path


# --- helpers for runners to assemble the stage payloads ----------------------


def stage2_payload_from_run(
    aggregated, detail_rows: list[dict]
) -> dict[str, dict]:
    """Build the per-idea Stage 2 payload the synthesis prompt expects.

    Stage 2 in this codebase runs per-idea, so the runner calls this once
    for each idea with the aggregated AdversarialResult plus the per-critic
    detail rows.
    """
    obj_counts = Counter(aggregated.objections)
    flag_counts = Counter(aggregated.cultural_flags)
    return {
        "survival_count": aggregated.survival_count,
        "total_critics": aggregated.total_critics,
        "top_objections": [o for o, _ in obj_counts.most_common(5)],
        "top_flags": dict(flag_counts.most_common(6)),
    }

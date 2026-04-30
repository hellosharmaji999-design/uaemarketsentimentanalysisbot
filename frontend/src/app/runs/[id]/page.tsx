"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  api,
  RankedIdea,
  RunDetail,
  Stage3Payload,
} from "@/lib/api";
import { streamRun, StreamEvent } from "@/lib/sse";
import { useViewPrefs } from "@/lib/prefs";
import { STAKES, Stake, emirateLabel } from "@/lib/taxonomy";
import { StatusPill } from "@/components/StatusPill";
import { Verdict } from "@/components/viz/Verdict";
import { StakeRadar } from "@/components/viz/StakeRadar";
import { PipelineStrip } from "@/components/viz/PipelineStrip";
import { Heatmap } from "@/components/viz/Heatmap";
import { UAEMap } from "@/components/viz/UAEMap";
import { Insights } from "@/components/viz/Insights";
import { AgentDrawer, AgentDrawerFilter } from "@/components/AgentDrawer";

export default function RunDetailPage() {
  const params = useParams<{ id: string }>();
  const runId = params.id;
  const { prefs } = useViewPrefs();

  const [events, setEvents] = useState<StreamEvent[]>([]);
  const [isRunning, setIsRunning] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const closeRef = useRef<(() => void) | null>(null);

  const [runMeta, setRunMeta] = useState<RunDetail | null>(null);
  const [stage3, setStage3] = useState<Stage3Payload | null>(null);
  const [stage5, setStage5] = useState<{
    ideas: { id: string; text: string }[];
    generated_pool: { id: string; text: string; angle?: string }[];
    ranked_ideas: RankedIdea[];
    confidence: string;
    key_insights: string[];
    watch_outs: string[];
    markdown_report: string;
    duration_s: number;
    total_cost_usd: number;
    stage_costs: Record<string, number>;
    mode?: string;
  } | null>(null);

  const [selectedIdea, setSelectedIdea] = useState<string | null>(null);
  const [stake, setStake] = useState<Stake>("action");
  const [drawer, setDrawer] = useState<AgentDrawerFilter | null>(null);

  const cumulativeCost = useMemo(() => {
    let total = 0;
    for (const e of events) {
      const c = (e.payload as { cost_usd?: number })?.cost_usd;
      if (typeof c === "number") total += c;
    }
    return total;
  }, [events]);

  function absorbEvents(evs: StreamEvent[]) {
    for (const ev of evs) {
      if (ev.event_type !== "stage_complete") continue;
      if (ev.stage === "stage3_stakes") {
        setStage3(ev.payload as unknown as Stage3Payload);
      } else if (ev.stage === "stage5_synthesis") {
        const p = ev.payload as Record<string, unknown>;
        setStage5({
          ideas: (p.ideas as { id: string; text: string }[]) ?? [],
          generated_pool:
            (p.generated_pool as { id: string; text: string; angle?: string }[]) ?? [],
          ranked_ideas: (p.ranked_ideas as RankedIdea[]) ?? [],
          confidence: (p.confidence as string) ?? "",
          key_insights: (p.key_insights as string[]) ?? [],
          watch_outs: (p.watch_outs as string[]) ?? [],
          markdown_report: (p.markdown_report as string) ?? "",
          duration_s: (p.duration_s as number) ?? 0,
          total_cost_usd: (p.total_cost_usd as number) ?? 0,
          stage_costs: (p.stage_costs as Record<string, number>) ?? {},
          mode: p.mode as string | undefined,
        });
        const top = (p.ranked_ideas as RankedIdea[])?.[0];
        if (top) setSelectedIdea((cur) => cur ?? top.idea_id);
      }
    }
  }

  useEffect(() => {
    if (!runId) return;
    let cancelled = false;

    api
      .getRun(runId)
      .then((detail: RunDetail) => {
        if (cancelled) return;
        setRunMeta(detail);
        const replay = detail.events.map((e) => ({
          stage: e.stage,
          event_type: e.event_type,
          payload: e.payload as Record<string, unknown>,
          ts: e.ts,
        }));
        setEvents(replay);
        absorbEvents(replay);
        if (detail.status === "complete" || detail.status === "failed") {
          setIsRunning(false);
          return;
        }
        const close = streamRun(runId, {
          onEvent: (ev) => {
            setEvents((prev) => {
              if (prev.some((p) => p.ts === ev.ts && p.event_type === ev.event_type)) {
                return prev;
              }
              return [...prev, ev];
            });
            absorbEvents([ev]);
          },
          onComplete: () => {
            setIsRunning(false);
            api.getRun(runId).then(setRunMeta).catch(() => {});
          },
          onError: (err) => {
            setError(err.message);
            setIsRunning(false);
          },
        });
        closeRef.current = close;
      })
      .catch((e) => {
        setError(e.message);
        setIsRunning(false);
      });

    return () => {
      cancelled = true;
      closeRef.current?.();
    };
  }, [runId]);

  // Per-emirate score for the map.
  const emirateScores = useMemo(() => {
    if (!stage3 || !selectedIdea) return {};
    const out: Record<string, number> = {};
    for (const [emi, st] of Object.entries(stage3.by_emirate || {})) {
      out[emi] = st?.[stake]?.[selectedIdea] ?? 0;
    }
    return out;
  }, [stage3, selectedIdea, stake]);

  // Stake values for the radar.
  const radarValues = useMemo(() => {
    if (!stage3 || !selectedIdea) return [0, 0, 0, 0];
    return STAKES.map((s) => stage3.rankings?.[s]?.[selectedIdea] ?? 0);
  }, [stage3, selectedIdea]);

  // Brief / meta line.
  const briefIdea = pickBriefIdea(runMeta);
  const briefSnapshot = pickBriefMeta(runMeta);
  const top = stage5?.ranked_ideas.find((r) => r.idea_id === selectedIdea) ??
    stage5?.ranked_ideas[0] ??
    null;

  const totalCost = stage5?.total_cost_usd ?? cumulativeCost;
  const duration = stage5?.duration_s;
  const status = runMeta?.status ?? (isRunning ? "running" : "running");
  const validation = runMeta?.validation_status ?? "—";

  return (
    <div className="page" style={{ paddingTop: 24 }}>
      {/* Run header */}
      <div
        style={{
          display: "flex",
          alignItems: "flex-start",
          justifyContent: "space-between",
          gap: 24,
          marginBottom: 20,
          flexWrap: "wrap",
        }}
      >
        <div style={{ minWidth: 0, flex: "1 1 480px" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
            <span className="eyebrow">Run</span>
            <span
              style={{
                fontFamily: "var(--font-mono)",
                fontSize: 12,
                color: "var(--ink-2)",
              }}
            >
              {runId}
            </span>
            <StatusPill status={status} />
            <span style={{ fontSize: 11, color: "var(--ink-3)", marginLeft: 4 }}>
              validation · {validation}
            </span>
          </div>
          <h1
            style={{
              fontSize: 28,
              fontWeight: 600,
              letterSpacing: "-0.02em",
              marginTop: 10,
              maxWidth: 720,
              lineHeight: 1.2,
            }}
          >
            {briefIdea ?? (stage5?.mode === "generate" ? "Generate-mode run" : "Reaction-mode run")}
          </h1>
          <div
            style={{
              display: "flex",
              gap: 18,
              marginTop: 12,
              fontSize: 12,
              color: "var(--ink-2)",
              flexWrap: "wrap",
            }}
          >
            <span>
              Mode ·{" "}
              <strong style={{ color: "var(--ink)", fontWeight: 500 }}>
                {stage5?.mode ?? briefSnapshot.mode ?? "—"}
              </strong>
            </span>
            <span>
              Sample ·{" "}
              <strong className="tnum" style={{ color: "var(--ink)", fontWeight: 500 }}>
                n={briefSnapshot.sample_size ?? "—"}
              </strong>
            </span>
            <span>
              Rounds ·{" "}
              <strong className="tnum" style={{ color: "var(--ink)", fontWeight: 500 }}>
                {briefSnapshot.rounds ?? "—"}
              </strong>
            </span>
            <span>
              Duration ·{" "}
              <strong className="tnum" style={{ color: "var(--ink)", fontWeight: 500 }}>
                {duration !== undefined ? `${duration.toFixed(1)}s` : isRunning ? "running…" : "—"}
              </strong>
            </span>
            <span>
              Cost ·{" "}
              <strong
                className="tnum"
                style={{
                  color: "var(--ink)",
                  fontWeight: 500,
                  fontFamily: "var(--font-mono)",
                }}
              >
                ${totalCost.toFixed(4)}
              </strong>
            </span>
          </div>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <Link href="/runs" className="btn">
            ← All runs
          </Link>
          <Link href="/" className="btn primary">
            New brief
          </Link>
        </div>
      </div>

      {error && (
        <div
          style={{
            margin: "0 0 14px",
            padding: 10,
            borderRadius: 6,
            background: "var(--neg-tint)",
            color: "var(--neg)",
            fontSize: 12,
          }}
        >
          {error}
        </div>
      )}

      <PipelineStrip events={events} />

      {/* Hero grid: Verdict + radar/confidence side-rail */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: prefs.layout === "split" ? "1.25fr 1fr" : "1fr",
          gap: 16,
          marginTop: 16,
        }}
      >
        <Verdict
          ranked={stage5?.ranked_ideas ?? []}
          stage3={stage3}
          confidence={stage5?.confidence}
          selected={selectedIdea}
          onSelect={setSelectedIdea}
        />
        {prefs.layout === "split" && (
          <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
            <div className="card flush">
              <div className="card-hd">
                <div className="card-hd-title">
                  Stake profile · {top?.headline ?? "select an idea"}
                </div>
                {top && (
                  <span
                    style={{
                      fontFamily: "var(--font-mono)",
                      fontSize: 11,
                      color: "var(--ink-3)",
                    }}
                  >
                    {top.idea_id}
                  </span>
                )}
              </div>
              <div style={{ padding: "16px 24px" }}>
                <StakeRadar values={radarValues} />
              </div>
            </div>
            <div className="card" style={{ background: "var(--surface-2)" }}>
              <div className="eyebrow" style={{ marginBottom: 6 }}>
                Synthesis confidence
              </div>
              <div style={{ display: "flex", alignItems: "baseline", gap: 8, flexWrap: "wrap" }}>
                <span
                  className="tnum"
                  style={{
                    fontFamily: "var(--font-display)",
                    fontSize: 32,
                    fontWeight: 600,
                    letterSpacing: "-0.02em",
                    color: "var(--accent)",
                  }}
                >
                  {top ? top.score.toFixed(2) : "—"}
                </span>
                <span style={{ fontSize: 13, color: "var(--ink-2)" }}>
                  {stage5?.confidence ||
                    (isRunning
                      ? "running stages, confidence will follow synthesis"
                      : "awaiting synthesis")}
                </span>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Geographic + heatmap row */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "1fr 1fr",
          gap: 16,
          marginTop: 16,
        }}
      >
        <div className="card flush">
          <div className="card-hd">
            <div className="card-hd-title">Geographic resonance</div>
            <StakeTabs stake={stake} onChange={setStake} />
          </div>
          <div style={{ padding: "20px 24px" }}>
            {selectedIdea ? (
              <UAEMap
                scoreByEmirate={emirateScores}
                mapStyle={prefs.mapStyle}
                metricLabel={`${stake} share for ${selectedIdea}`}
                onSelect={(emi) =>
                  setDrawer({
                    emirate: emi,
                    title: `Sample agents in ${emirateLabel(emi)}`,
                  })
                }
              />
            ) : (
              <EmptyHint label="Select a ranked idea above" />
            )}
          </div>
        </div>

        <div className="card flush">
          <div className="card-hd">
            <div className="card-hd-title">
              Segment grid · {stake} · {selectedIdea ?? "—"}
            </div>
            <span style={{ fontSize: 11, color: "var(--ink-3)" }}>
              click a cell for sample agents
            </span>
          </div>
          <div style={{ padding: 16 }}>
            {selectedIdea ? (
              <Heatmap
                data={stage3?.by_nationality_archetype ?? null}
                ideaId={selectedIdea}
                stake={stake}
                style={prefs.heatStyle}
                onCell={(nat, arch) =>
                  setDrawer({
                    nationality: nat,
                    archetype: arch,
                    title: `Sample ${nat} · ${arch} agents`,
                  })
                }
              />
            ) : (
              <EmptyHint label="Select a ranked idea above" />
            )}
          </div>
          {/* legend */}
          <div
            style={{
              padding: "0 16px 14px",
              display: "flex",
              alignItems: "center",
              gap: 10,
              fontSize: 11,
              color: "var(--ink-3)",
            }}
          >
            <span>0</span>
            <div
              style={{
                display: "flex",
                height: 6,
                flex: 1,
                borderRadius: 3,
                overflow: "hidden",
              }}
            >
              {[
                "--sent-1",
                "--sent-2",
                "--sent-3",
                "--sent-4",
                "--sent-5",
                "--sent-6",
                "--sent-7",
              ].map((c) => (
                <div key={c} style={{ flex: 1, background: `var(${c})` }} />
              ))}
            </div>
            <span>1.0</span>
          </div>
        </div>
      </div>

      <div style={{ marginTop: 16 }}>
        <Insights
          insights={stage5?.key_insights ?? []}
          watchOuts={stage5?.watch_outs ?? []}
        />
      </div>

      {/* Markdown report */}
      {stage5?.markdown_report && (
        <details
          className="card"
          style={{ marginTop: 16, padding: 0 }}
        >
          <summary
            style={{
              cursor: "pointer",
              listStyle: "none",
              padding: "14px 24px",
              borderBottom: "1px solid var(--hairline)",
              fontSize: 11,
              fontWeight: 500,
              textTransform: "uppercase",
              letterSpacing: ".08em",
              color: "var(--ink-2)",
            }}
          >
            Markdown report
          </summary>
          <pre
            className="scroll"
            style={{
              maxHeight: "28rem",
              overflow: "auto",
              whiteSpace: "pre-wrap",
              padding: "16px 24px",
              fontSize: 12,
              lineHeight: 1.6,
              color: "var(--ink)",
              fontFamily: "var(--font-mono)",
              margin: 0,
            }}
          >
            {stage5.markdown_report}
          </pre>
        </details>
      )}

      {/* Footer meta */}
      <div
        style={{
          display: "flex",
          gap: 24,
          marginTop: 24,
          paddingTop: 16,
          borderTop: "1px solid var(--hairline)",
          fontSize: 11,
          color: "var(--ink-3)",
          fontFamily: "var(--font-mono)",
          flexWrap: "wrap",
        }}
      >
        <span>run · {runId}</span>
        {runMeta?.created_at && (
          <span>created · {new Date(runMeta.created_at).toLocaleString()}</span>
        )}
        {runMeta?.completed_at && (
          <span>finished · {new Date(runMeta.completed_at).toLocaleString()}</span>
        )}
        <span>engine · synth-pop-v0.4</span>
        <span>llm · mock-or-real per backend</span>
      </div>

      <AgentDrawer
        open={!!drawer}
        filter={drawer}
        onClose={() => setDrawer(null)}
      />
    </div>
  );
}

function StakeTabs({ stake, onChange }: { stake: Stake; onChange: (s: Stake) => void }) {
  return (
    <div
      style={{
        display: "flex",
        gap: 2,
        padding: 3,
        background: "var(--surface-2)",
        borderRadius: 6,
        border: "1px solid var(--hairline)",
      }}
    >
      {STAKES.map((s) => (
        <button
          key={s}
          onClick={() => onChange(s)}
          className="btn"
          style={{
            background: stake === s ? "var(--surface)" : "transparent",
            border: "none",
            boxShadow: stake === s ? "var(--sh-1)" : "none",
            padding: "5px 12px",
            fontSize: 12,
            textTransform: "capitalize",
          }}
        >
          {s}
        </button>
      ))}
    </div>
  );
}

function EmptyHint({ label }: { label: string }) {
  return (
    <div
      style={{
        padding: "32px 16px",
        textAlign: "center",
        fontSize: 12,
        color: "var(--ink-3)",
      }}
    >
      {label}
    </div>
  );
}

function pickBriefIdea(run: RunDetail | null): string | null {
  if (!run) return null;
  const b = run.brief as Record<string, unknown>;
  const c = (b.campaign_text as string) || (b.goal_text as string) || "";
  if (!c) return null;
  return c.length > 200 ? c.slice(0, 200) + "…" : c;
}

function pickBriefMeta(run: RunDetail | null): {
  mode?: string;
  sample_size?: number;
  rounds?: number;
} {
  if (!run) return {};
  const b = run.brief as Record<string, unknown>;
  return {
    mode: b.mode as string | undefined,
    sample_size: b.sample_size as number | undefined,
    rounds: b.rounds as number | undefined,
  };
}

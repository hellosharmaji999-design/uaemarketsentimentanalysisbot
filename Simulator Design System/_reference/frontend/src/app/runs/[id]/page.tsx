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
import { ProgressFeed } from "@/components/ProgressFeed";
import { SegmentGrid } from "@/components/SegmentGrid";
import { UAEMap } from "@/components/UAEMap";
import { AgentInspector } from "@/components/AgentInspector";

const STAKE_TYPES = ["attention", "money", "social", "action"] as const;
type StakeType = (typeof STAKE_TYPES)[number];

export default function RunDetailPage() {
  const params = useParams<{ id: string }>();
  const runId = params.id;

  const [events, setEvents] = useState<StreamEvent[]>([]);
  const [isRunning, setIsRunning] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const closeRef = useRef<(() => void) | null>(null);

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
  const [selectedStake, setSelectedStake] = useState<StakeType>("action");
  const [inspector, setInspector] = useState<
    | { nationality?: string; archetype?: string; emirate?: string; title: string }
    | null
  >(null);

  const cumulativeCost = useMemo(() => {
    let total = 0;
    for (const e of events) {
      const c = (e.payload as { cost_usd?: number })?.cost_usd;
      if (typeof c === "number") total += c;
    }
    return total;
  }, [events]);

  // Subscribe to SSE for live runs; if the run is already complete, fall back
  // to GET /api/runs/{id} and replay events into the same state.
  useEffect(() => {
    if (!runId) return;
    let cancelled = false;

    api
      .getRun(runId)
      .then((detail: RunDetail) => {
        if (cancelled) return;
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
        // Still running — open SSE for the rest.
        const close = streamRun(runId, {
          onEvent: (ev) => {
            // Avoid double-counting events we already saw in the replay.
            setEvents((prev) => {
              if (prev.some((p) => p.ts === ev.ts && p.event_type === ev.event_type)) {
                return prev;
              }
              return [...prev, ev];
            });
            absorbEvents([ev]);
          },
          onComplete: () => setIsRunning(false),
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
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runId]);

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
        // Default-select the top-ranked idea for the grid + map.
        const top = (p.ranked_ideas as RankedIdea[])?.[0];
        if (top) setSelectedIdea((cur) => cur ?? top.idea_id);
      }
    }
  }

  // Per-emirate score for the map, derived from stage 3 by_emirate.
  const emirateScores = useMemo(() => {
    if (!stage3 || !selectedIdea) return {};
    const out: Record<string, number> = {};
    for (const [emi, st] of Object.entries(stage3.by_emirate || {})) {
      out[emi] = st?.[selectedStake]?.[selectedIdea] ?? 0;
    }
    return out;
  }, [stage3, selectedIdea, selectedStake]);

  return (
    <main className="mx-auto max-w-6xl space-y-6 px-6 py-8">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <div>
          <div className="text-xs uppercase tracking-wide text-zinc-500">
            run · <span className="font-mono text-zinc-700">{runId.slice(0, 12)}</span>
          </div>
          <h1 className="text-2xl font-semibold tracking-tight">
            {stage5?.mode === "generate" ? "Generate-mode run" : "Reaction-mode run"}
          </h1>
        </div>
        <Link href="/runs" className="text-sm text-zinc-600 underline">
          ← all runs
        </Link>
      </div>

      {error && (
        <div className="rounded border border-red-200 bg-red-50 p-3 text-sm text-red-800">
          {error}
        </div>
      )}

      <ProgressFeed
        events={events}
        isRunning={isRunning}
        cumulativeCost={cumulativeCost}
      />

      {stage5 && (
        <>
          <section className="rounded-lg border border-zinc-200 bg-white p-5">
            <div className="flex flex-wrap items-baseline justify-between gap-3">
              <h2 className="text-sm font-semibold uppercase tracking-wide text-zinc-700">
                Verdict
              </h2>
              <span className="rounded-full bg-sky-100 px-3 py-1 text-xs font-medium text-sky-900 ring-1 ring-sky-300">
                {stage5.confidence}
              </span>
            </div>
            <ol className="mt-3 space-y-2">
              {stage5.ranked_ideas.map((r) => (
                <li
                  key={r.idea_id}
                  onClick={() => setSelectedIdea(r.idea_id)}
                  className={`cursor-pointer rounded-md border p-3 transition ${
                    selectedIdea === r.idea_id
                      ? "border-emerald-300 bg-emerald-50"
                      : "border-zinc-100 bg-zinc-50 hover:bg-white"
                  }`}
                >
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <div className="flex items-baseline gap-2">
                      <span className="text-base font-semibold">#{r.rank}</span>
                      <span className="font-mono text-xs text-zinc-500">{r.idea_id}</span>
                      <span className="text-sm font-medium">{r.headline}</span>
                    </div>
                    <span className="rounded bg-emerald-600 px-2 py-0.5 text-xs font-medium text-white">
                      score {r.score.toFixed(2)}
                    </span>
                  </div>
                  <p className="mt-1 text-xs italic text-zinc-600">{r.text}</p>
                </li>
              ))}
            </ol>
          </section>

          {stage3 && selectedIdea && (
            <section className="grid gap-4 lg:grid-cols-[1fr_1fr]">
              <UAEMap
                scoreByEmirate={emirateScores}
                metricLabel={`${selectedStake} share for ${selectedIdea}`}
                selected={null}
                onSelect={(emi) =>
                  setInspector({
                    emirate: emi,
                    title: `Sample agents in ${emi}`,
                  })
                }
              />
              <div className="rounded-lg border border-zinc-200 bg-white p-4">
                <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
                  <h3 className="text-sm font-semibold uppercase tracking-wide text-zinc-700">
                    Stake
                  </h3>
                  <div className="flex gap-1 text-xs">
                    {STAKE_TYPES.map((s) => (
                      <button
                        key={s}
                        onClick={() => setSelectedStake(s)}
                        className={`rounded px-2 py-1 ${
                          selectedStake === s
                            ? "bg-emerald-600 text-white"
                            : "bg-emerald-50 text-emerald-800 hover:bg-emerald-100"
                        }`}
                      >
                        {s}
                      </button>
                    ))}
                  </div>
                </div>
                <p className="text-xs text-zinc-600">
                  Idea: <span className="font-mono">{selectedIdea}</span> · stake:{" "}
                  <span className="font-medium">{selectedStake}</span>. Click a grid cell on
                  the right or an emirate above to inspect sample agents from that bucket.
                </p>
                <p className="mt-3 text-xs text-zinc-500">
                  scale: how many of the bucket&apos;s voters picked this idea for this stake
                </p>
              </div>
            </section>
          )}

          {stage3 && selectedIdea && (
            <SegmentGrid
              data={stage3.by_nationality_archetype}
              ideaId={selectedIdea}
              stake={selectedStake}
              onCellClick={(nat, arch) =>
                setInspector({
                  nationality: nat,
                  archetype: arch,
                  title: `Sample ${nat} · ${arch} agents`,
                })
              }
            />
          )}

          <section className="grid gap-3 lg:grid-cols-2">
            <div className="rounded-lg border border-zinc-200 bg-white p-4">
              <h3 className="mb-2 text-sm font-semibold uppercase tracking-wide text-zinc-700">
                Key insights
              </h3>
              <ul className="list-disc space-y-1 pl-5 text-sm text-zinc-800">
                {stage5.key_insights.map((s, i) => (
                  <li key={i}>{s}</li>
                ))}
              </ul>
            </div>
            <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
              <h3 className="mb-2 text-sm font-semibold uppercase tracking-wide text-amber-900">
                What to keep an eye on
              </h3>
              <ul className="list-disc space-y-1 pl-5 text-sm text-amber-900">
                {stage5.watch_outs.map((s, i) => (
                  <li key={i}>{s}</li>
                ))}
              </ul>
            </div>
          </section>

          <details className="rounded-lg border border-zinc-200 bg-white">
            <summary className="cursor-pointer select-none border-b border-zinc-100 px-4 py-3 text-sm font-semibold uppercase tracking-wide text-zinc-700">
              Markdown report
            </summary>
            <pre className="max-h-[28rem] overflow-auto whitespace-pre-wrap p-4 text-xs leading-relaxed text-zinc-800">
              {stage5.markdown_report}
            </pre>
          </details>

          <section className="text-xs text-zinc-500">
            duration {stage5.duration_s.toFixed(2)}s · total cost $
            {stage5.total_cost_usd.toFixed(4)} · stages{" "}
            {Object.entries(stage5.stage_costs)
              .filter(([, v]) => v > 0)
              .map(([k, v]) => `${k} $${v.toFixed(4)}`)
              .join(" · ")}
          </section>
        </>
      )}

      <AgentInspector filter={inspector} onClose={() => setInspector(null)} />
    </main>
  );
}

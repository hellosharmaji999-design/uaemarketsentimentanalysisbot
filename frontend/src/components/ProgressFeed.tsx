"use client";

import { StreamEvent } from "@/lib/sse";

export type ProgressFeedProps = {
  events: StreamEvent[];
  isRunning: boolean;
  cumulativeCost: number;
};

const STAGE_ORDER = [
  "stage1_generate",
  "stage2_adversarial",
  "stage3_stakes",
  "stage4_equilibrium",
  "stage5_synthesis",
];

const STAGE_LABEL: Record<string, string> = {
  stage1_generate: "Stage 1 · Generate",
  stage2_adversarial: "Stage 2 · Adversarial",
  stage3_stakes: "Stage 3 · Stakes",
  stage4_equilibrium: "Stage 4 · Equilibrium",
  stage5_synthesis: "Stage 5 · Synthesis",
};

export function ProgressFeed({ events, isRunning, cumulativeCost }: ProgressFeedProps) {
  const completedStages = new Set(
    events.filter((e) => e.event_type === "stage_complete").map((e) => e.stage),
  );
  const failed = events.some((e) => e.event_type === "pipeline_failed");
  const completed = events.some((e) => e.event_type === "pipeline_complete");

  return (
    <div className="rounded-lg border border-zinc-200 bg-white p-4">
      <div className="mb-3 flex items-baseline justify-between">
        <h3 className="text-sm font-semibold uppercase tracking-wide text-zinc-700">
          Progress
        </h3>
        <span className="font-mono text-xs text-zinc-600">
          cumulative cost ${cumulativeCost.toFixed(4)}
        </span>
      </div>
      <ol className="mb-3 grid gap-1 text-xs sm:grid-cols-5">
        {STAGE_ORDER.map((s) => {
          const done = completedStages.has(s);
          const isActive = isRunning && !done;
          return (
            <li
              key={s}
              className={`rounded border px-2 py-1.5 ${
                done
                  ? "border-emerald-200 bg-emerald-50 text-emerald-900"
                  : isActive
                  ? "border-sky-200 bg-sky-50 text-sky-900"
                  : "border-zinc-200 bg-zinc-50 text-zinc-500"
              }`}
            >
              <div className="flex items-center gap-1">
                {done ? (
                  <span>✓</span>
                ) : isActive ? (
                  <span className="inline-block h-1.5 w-1.5 animate-pulse rounded-full bg-sky-500" />
                ) : (
                  <span className="inline-block h-1.5 w-1.5 rounded-full bg-zinc-300" />
                )}
                <span className="font-medium">{STAGE_LABEL[s] ?? s}</span>
              </div>
            </li>
          );
        })}
      </ol>
      <div className="max-h-48 overflow-y-auto rounded bg-zinc-50 p-2">
        <ol className="space-y-0.5 font-mono text-xs text-zinc-700">
          {events.map((ev, i) => {
            const cost = (ev.payload?.cost_usd as number | undefined) ?? null;
            const ideaId = (ev.payload?.idea_id as string | undefined) ?? null;
            return (
              <li key={i} className="flex items-baseline gap-2">
                <span className="text-zinc-400">{i + 1}.</span>
                <span className="rounded bg-white px-1 text-zinc-500 ring-1 ring-zinc-200">
                  {ev.event_type}
                </span>
                <span className="text-zinc-700">{ev.stage}</span>
                {ideaId && <span className="text-zinc-500">· {ideaId}</span>}
                {cost !== null && (
                  <span className="ml-auto text-zinc-500">${cost.toFixed(4)}</span>
                )}
              </li>
            );
          })}
        </ol>
      </div>
      {failed && (
        <div className="mt-2 rounded border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-800">
          pipeline failed
        </div>
      )}
      {completed && !failed && (
        <div className="mt-2 rounded border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
          pipeline complete
        </div>
      )}
    </div>
  );
}

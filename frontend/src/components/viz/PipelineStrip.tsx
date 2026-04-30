"use client";

import { useMemo } from "react";
import { StreamEvent } from "@/lib/sse";

const STAGES: { id: string; key: string; num: string; label: string }[] = [
  { id: "stage1_generate",     key: "generate",     num: "01", label: "Generate" },
  { id: "stage2_adversarial",  key: "adversarial",  num: "02", label: "Adversarial" },
  { id: "stage3_stakes",       key: "stakes",       num: "03", label: "Stakes" },
  { id: "stage4_equilibrium",  key: "equilibrium",  num: "04", label: "Equilibrium" },
  { id: "stage5_synthesis",    key: "synthesis",    num: "05", label: "Synthesis" },
];

type StageState = "idle" | "running" | "complete" | "failed";

type StageInfo = {
  state: StageState;
  duration_s?: number;
  cost_usd?: number;
};

function computeStages(events: StreamEvent[]): Record<string, StageInfo> {
  const out: Record<string, StageInfo> = {};
  for (const s of STAGES) out[s.id] = { state: "idle" };

  for (const ev of events) {
    const info = out[ev.stage];
    if (!info) continue;
    if (ev.event_type === "stage_started") {
      info.state = info.state === "complete" ? info.state : "running";
    } else if (ev.event_type === "stage_complete") {
      info.state = "complete";
      const p = ev.payload as { duration_s?: number; cost_usd?: number };
      if (typeof p.duration_s === "number") info.duration_s = p.duration_s;
      if (typeof p.cost_usd === "number") info.cost_usd = p.cost_usd;
    } else if (ev.event_type === "stage_failed") {
      info.state = "failed";
    }
  }
  return out;
}

export function PipelineStrip({ events }: { events: StreamEvent[] }) {
  const stages = useMemo(() => computeStages(events), [events]);
  return (
    <div className="card flush" style={{ display: "flex", alignItems: "stretch" }}>
      {STAGES.map((s, i) => {
        const info = stages[s.id];
        const dotColor =
          info.state === "complete"
            ? "var(--pos)"
            : info.state === "running"
            ? "var(--info)"
            : info.state === "failed"
            ? "var(--neg)"
            : "var(--ink-4)";
        const animate = info.state === "running";
        return (
          <div
            key={s.id}
            style={{
              flex: 1,
              padding: "12px 18px",
              borderRight:
                i === STAGES.length - 1 ? "none" : "1px solid var(--hairline)",
              display: "flex",
              flexDirection: "column",
              gap: 4,
              opacity: info.state === "idle" ? 0.6 : 1,
              transition: "opacity var(--dur-base) var(--ease-out)",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <span
                style={{
                  fontFamily: "var(--font-mono)",
                  fontSize: 11,
                  color: "var(--ink-3)",
                }}
              >
                {s.num}
              </span>
              <span style={{ fontSize: 13, fontWeight: 500 }}>{s.label}</span>
              <span
                style={{
                  marginLeft: "auto",
                  width: 6,
                  height: 6,
                  borderRadius: 3,
                  background: dotColor,
                  animation: animate ? "pulse 1.6s var(--ease-out) infinite" : "none",
                }}
              />
            </div>
            <div
              className="tnum"
              style={{
                fontFamily: "var(--font-mono)",
                fontSize: 11,
                color: "var(--ink-2)",
                display: "flex",
                justifyContent: "space-between",
              }}
            >
              <span>
                {info.duration_s !== undefined
                  ? `${info.duration_s.toFixed(1)}s`
                  : info.state === "running"
                  ? "running…"
                  : info.state === "failed"
                  ? "failed"
                  : "—"}
              </span>
              <span>
                {info.cost_usd !== undefined ? `$${info.cost_usd.toFixed(3)}` : "—"}
              </span>
            </div>
          </div>
        );
      })}
    </div>
  );
}

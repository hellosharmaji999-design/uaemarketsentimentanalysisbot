"use client";

import { STAKES } from "@/lib/taxonomy";

export type StakeRadarProps = {
  /** values in [0,1], one per stake in the order of STAKES */
  values: number[];
};

export function StakeRadar({ values }: StakeRadarProps) {
  const cx = 90;
  const cy = 90;
  const R = 62;

  const pts = STAKES.map((_, i) => {
    const a = (i / STAKES.length) * Math.PI * 2 - Math.PI / 2;
    const v = clamp01(values[i] ?? 0);
    return [cx + Math.cos(a) * R * v, cy + Math.sin(a) * R * v];
  });

  const path =
    pts
      .map((p, i) => `${i === 0 ? "M" : "L"}${p[0].toFixed(1)},${p[1].toFixed(1)}`)
      .join(" ") + "Z";

  return (
    <svg viewBox="0 0 180 180" style={{ width: "100%", height: 180, display: "block" }}>
      {[1, 0.75, 0.5, 0.25].map((k) => (
        <circle
          key={k}
          cx={cx}
          cy={cy}
          r={R * k}
          fill="none"
          stroke="var(--hairline)"
          strokeWidth="1"
        />
      ))}
      {STAKES.map((s, i) => {
        const a = (i / STAKES.length) * Math.PI * 2 - Math.PI / 2;
        return (
          <line
            key={s}
            x1={cx}
            y1={cy}
            x2={cx + Math.cos(a) * R}
            y2={cy + Math.sin(a) * R}
            stroke="var(--hairline)"
            strokeWidth="1"
          />
        );
      })}
      <path
        d={path}
        fill="var(--accent)"
        fillOpacity="0.15"
        stroke="var(--accent)"
        strokeWidth="1.5"
        strokeLinejoin="round"
        style={{ transition: "d 240ms var(--ease-out-expo)" }}
      />
      {pts.map((p, i) => (
        <circle key={i} cx={p[0]} cy={p[1]} r="3" fill="var(--accent)" />
      ))}
      {STAKES.map((s, i) => {
        const a = (i / STAKES.length) * Math.PI * 2 - Math.PI / 2;
        const x = cx + Math.cos(a) * (R + 14);
        const y = cy + Math.sin(a) * (R + 14);
        return (
          <text
            key={s}
            x={x}
            y={y}
            textAnchor="middle"
            dominantBaseline="middle"
            fontSize="10"
            fill="var(--ink-2)"
            style={{
              fontFamily: "var(--font-text)",
              letterSpacing: ".04em",
              textTransform: "uppercase",
            }}
          >
            {s}
          </text>
        );
      })}
    </svg>
  );
}

function clamp01(v: number): number {
  if (Number.isNaN(v)) return 0;
  return Math.max(0, Math.min(1, v));
}

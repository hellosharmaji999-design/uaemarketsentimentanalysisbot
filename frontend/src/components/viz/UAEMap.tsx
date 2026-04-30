"use client";

import { EMIRATES, EMIRATE_POLYGONS, colorForScore } from "@/lib/taxonomy";
import { MapStyle } from "@/lib/prefs";

export type UAEMapProps = {
  scoreByEmirate: Record<string, number>;
  mapStyle?: MapStyle;
  onSelect?: (emirateId: string) => void;
  metricLabel?: string;
};

function clamp01(v: number | undefined): number {
  if (typeof v !== "number" || Number.isNaN(v)) return 0;
  return Math.max(0, Math.min(1, v));
}

export function UAEMap({
  scoreByEmirate,
  mapStyle = "stylized",
  onSelect,
  metricLabel,
}: UAEMapProps) {
  if (mapStyle === "abstract") {
    return (
      <div>
        <div style={{ display: "grid", gridTemplateColumns: `repeat(${EMIRATES.length}, 1fr)`, gap: 4 }}>
          {EMIRATES.map((e) => {
            const v = clamp01(scoreByEmirate[e.id]);
            return (
              <div
                key={e.id}
                onClick={() => onSelect?.(e.id)}
                style={{
                  background: colorForScore(v),
                  padding: "16px 10px 12px",
                  borderRadius: 4,
                  cursor: onSelect ? "pointer" : "default",
                  transition: "background var(--dur-base) var(--ease-out-expo)",
                }}
              >
                <div
                  style={{
                    fontSize: 10,
                    color: v > 0.55 ? "rgba(255,255,255,.85)" : "var(--ink-2)",
                    letterSpacing: ".06em",
                    textTransform: "uppercase",
                  }}
                >
                  {e.short}
                </div>
                <div
                  className="tnum"
                  style={{
                    fontFamily: "var(--font-display)",
                    fontSize: 22,
                    fontWeight: 600,
                    color: v > 0.55 ? "white" : "var(--ink)",
                    marginTop: 6,
                    letterSpacing: "-0.01em",
                  }}
                >
                  {v.toFixed(2)}
                </div>
                <div
                  style={{
                    fontSize: 10,
                    color: v > 0.55 ? "rgba(255,255,255,.7)" : "var(--ink-3)",
                    marginTop: 2,
                  }}
                >
                  {e.label}
                </div>
              </div>
            );
          })}
        </div>
        {metricLabel && (
          <div style={{ marginTop: 10, fontSize: 11, color: "var(--ink-3)" }}>
            filled by {metricLabel}
          </div>
        )}
      </div>
    );
  }

  const usePattern = mapStyle === "accurate";

  return (
    <svg viewBox="0 0 430 320" style={{ width: "100%", height: 280 }}>
      {usePattern && (
        <>
          <defs>
            <pattern id="sim-uae-grid" width="20" height="20" patternUnits="userSpaceOnUse">
              <path
                d="M 20 0 L 0 0 0 20"
                fill="none"
                stroke="var(--hairline-2)"
                strokeWidth="0.5"
              />
            </pattern>
          </defs>
          <rect width="430" height="320" fill="url(#sim-uae-grid)" />
        </>
      )}
      {EMIRATE_POLYGONS.map((p) => {
        const v = clamp01(scoreByEmirate[p.id]);
        const stroke = usePattern ? "var(--ink)" : "var(--hairline-strong)";
        const sw = usePattern ? "0.75" : "1";
        return (
          <g
            key={p.id}
            onClick={() => onSelect?.(p.id)}
            style={{ cursor: onSelect ? "pointer" : "default" }}
          >
            <path
              d={p.d}
              fill={colorForScore(v)}
              stroke={stroke}
              strokeWidth={sw}
              opacity={usePattern ? 0.95 : 1}
              style={{ transition: "fill var(--dur-base) var(--ease-out-expo)" }}
            />
            <text
              x={p.lx}
              y={p.ly}
              textAnchor="middle"
              fontSize="11"
              fontWeight="500"
              fill={v > 0.55 ? "white" : "var(--ink)"}
            >
              {p.label}
            </text>
            <text
              x={p.lx}
              y={p.ly + 13}
              textAnchor="middle"
              fontSize="10"
              fill={v > 0.55 ? "rgba(255,255,255,.85)" : "var(--ink-2)"}
              style={{ fontFamily: "var(--font-mono)" }}
            >
              {v.toFixed(2)}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

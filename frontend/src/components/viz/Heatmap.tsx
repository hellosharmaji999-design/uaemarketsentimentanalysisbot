"use client";

import { useMemo } from "react";
import {
  NATIONALITIES,
  ARCHETYPES,
  colorForScore,
  Stake,
  archetypeLabel,
  nationalityLabel,
} from "@/lib/taxonomy";
import { HeatStyle } from "@/lib/prefs";

export type HeatmapData = Record<
  string,
  Record<string, Record<string, Record<string, number>>>
>;

export type HeatmapProps = {
  data: HeatmapData | null;
  ideaId: string;
  stake: Stake;
  style?: HeatStyle;
  onCell?: (nationality: string, archetype: string) => void;
};

function buildMatrix(
  data: HeatmapData | null,
  stake: Stake,
  ideaId: string,
): number[][] {
  return NATIONALITIES.map((n) =>
    ARCHETYPES.map((a) => {
      const v = data?.[n.id]?.[a.id]?.[stake]?.[ideaId];
      if (typeof v !== "number" || Number.isNaN(v)) return 0;
      return Math.max(0, Math.min(1, v));
    }),
  );
}

export function Heatmap({ data, ideaId, stake, style = "grid", onCell }: HeatmapProps) {
  const matrix = useMemo(() => buildMatrix(data, stake, ideaId), [data, stake, ideaId]);

  if (style === "ridgeline") {
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 4, padding: "8px 4px" }}>
        {NATIONALITIES.map((n, i) => {
          const vs = matrix[i];
          const N = 80;
          const ys = Array.from({ length: N }, (_, k) => {
            const x = k / (N - 1);
            let y = 0;
            vs.forEach((v, j) => {
              const c = (j + 0.5) / vs.length;
              y += v * Math.exp(-((x - c) ** 2) * 80);
            });
            return y;
          });
          const max = Math.max(...ys, 0.01);
          const norm = ys.map((y) => 26 - (y / max) * 24);
          const path =
            "M0," +
            norm[0].toFixed(1) +
            norm
              .map((y, k) => " L" + ((k * 200) / (N - 1)).toFixed(1) + "," + y.toFixed(1))
              .join("") +
            " L200,28 L0,28 Z";
          const avg = vs.reduce((s, v) => s + v, 0) / Math.max(vs.length, 1);
          return (
            <div
              key={n.id}
              style={{
                display: "grid",
                gridTemplateColumns: "180px 1fr 50px",
                alignItems: "center",
                gap: 12,
              }}
            >
              <div style={{ fontSize: 12, color: "var(--ink)" }}>{n.label}</div>
              <svg
                viewBox="0 0 200 28"
                preserveAspectRatio="none"
                style={{ width: "100%", height: 28 }}
              >
                <path
                  d={path}
                  fill="var(--accent)"
                  fillOpacity="0.15"
                  stroke="var(--accent)"
                  strokeWidth="1"
                />
              </svg>
              <div
                className="tnum"
                style={{
                  fontFamily: "var(--font-mono)",
                  fontSize: 11,
                  color: "var(--ink-2)",
                  textAlign: "right",
                }}
              >
                {avg.toFixed(2)}
              </div>
            </div>
          );
        })}
      </div>
    );
  }

  if (style === "smallmult") {
    return (
      <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 8 }}>
        {NATIONALITIES.map((n, i) => (
          <div
            key={n.id}
            style={{
              border: "1px solid var(--hairline)",
              borderRadius: 6,
              padding: 10,
              background: "var(--surface)",
            }}
          >
            <div style={{ fontSize: 11, color: "var(--ink-2)", marginBottom: 6 }}>{n.label}</div>
            <div style={{ display: "flex", alignItems: "flex-end", height: 36, gap: 3 }}>
              {ARCHETYPES.map((a, j) => {
                const v = matrix[i][j];
                return (
                  <div
                    key={a.id}
                    title={`${a.label}: ${v.toFixed(2)}`}
                    onClick={() => onCell?.(n.id, a.id)}
                    style={{
                      flex: 1,
                      height: `${4 + v * 32}px`,
                      background: colorForScore(v),
                      borderRadius: 1,
                      cursor: onCell ? "pointer" : "default",
                      transition: "height var(--dur-base) var(--ease-out-expo)",
                    }}
                  />
                );
              })}
            </div>
          </div>
        ))}
      </div>
    );
  }

  // grid (default)
  return (
    <div style={{ overflowX: "auto" }}>
      <table
        style={{
          width: "100%",
          borderCollapse: "separate",
          borderSpacing: 2,
          fontSize: 11,
        }}
      >
        <thead>
          <tr>
            <th
              style={{
                padding: "4px 8px",
                textAlign: "left",
                color: "var(--ink-3)",
                fontWeight: 500,
                fontSize: 10,
                textTransform: "uppercase",
                letterSpacing: ".06em",
              }}
            >
              Nationality \ Archetype
            </th>
            {ARCHETYPES.map((a) => (
              <th
                key={a.id}
                style={{
                  padding: "4px 8px",
                  textAlign: "center",
                  color: "var(--ink-2)",
                  fontWeight: 500,
                  fontSize: 10,
                }}
              >
                {a.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {NATIONALITIES.map((n, i) => (
            <tr key={n.id}>
              <td style={{ padding: "4px 8px", color: "var(--ink)", fontSize: 12 }}>
                {n.label}
              </td>
              {ARCHETYPES.map((a, j) => {
                const v = matrix[i][j];
                return (
                  <td
                    key={a.id}
                    onClick={() => onCell?.(n.id, a.id)}
                    className="tnum"
                    style={{
                      background: colorForScore(v),
                      color: v > 0.55 ? "white" : "var(--ink)",
                      textAlign: "right",
                      padding: "8px 10px",
                      borderRadius: 3,
                      fontFamily: "var(--font-mono)",
                      fontSize: 11,
                      cursor: onCell ? "pointer" : "default",
                      transition: "background var(--dur-base) var(--ease-out-expo)",
                    }}
                    title={`${nationalityLabel(n.id)} · ${archetypeLabel(a.id)}: ${v.toFixed(2)}`}
                  >
                    {v > 0.04 ? v.toFixed(2) : "·"}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

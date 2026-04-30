"use client";

import { RankedIdea, Stage3Payload } from "@/lib/api";
import { STAKES } from "@/lib/taxonomy";

export type VerdictProps = {
  ranked: RankedIdea[];
  stage3: Stage3Payload | null;
  confidence?: string;
  selected: string | null;
  onSelect: (ideaId: string) => void;
};

function stakeShare(stage3: Stage3Payload | null, stake: string, ideaId: string): number {
  if (!stage3?.rankings) return 0;
  const v = stage3.rankings[stake]?.[ideaId];
  return typeof v === "number" ? Math.max(0, Math.min(1, v)) : 0;
}

export function Verdict({ ranked, stage3, confidence, selected, onSelect }: VerdictProps) {
  const conf = confidence?.trim() || "—";
  const confClass = /high/i.test(conf) ? "live" : /low/i.test(conf) ? "warn" : "run";
  return (
    <div className="card flush">
      <div className="card-hd">
        <div className="card-hd-title">Verdict · ranked ideas</div>
        <span className={`pill ${confClass}`}>
          <span className="dot" />
          {conf}
        </span>
      </div>
      <ol style={{ listStyle: "none", margin: 0, padding: 0 }}>
        {ranked.length === 0 && (
          <li
            style={{
              padding: "32px 24px",
              fontSize: 12,
              color: "var(--ink-3)",
              textAlign: "center",
            }}
          >
            waiting for stage 5 synthesis…
          </li>
        )}
        {ranked.map((r, i) => {
          const isSel = selected === r.idea_id;
          const stakes = STAKES.map((s) => ({
            id: s,
            v: stakeShare(stage3, s, r.idea_id),
          }));
          return (
            <li
              key={r.idea_id}
              onClick={() => onSelect(r.idea_id)}
              style={{
                display: "grid",
                gridTemplateColumns: "44px 1fr 70px",
                gap: 16,
                alignItems: "center",
                padding: "16px 24px",
                borderBottom:
                  i === ranked.length - 1 ? "none" : "1px solid var(--hairline-2)",
                background: isSel ? "var(--accent-tint)" : "transparent",
                borderLeft: `3px solid ${isSel ? "var(--accent)" : "transparent"}`,
                cursor: "pointer",
                transition:
                  "background var(--dur-fast) var(--ease-out), border-color var(--dur-fast) var(--ease-out)",
              }}
            >
              <div
                style={{
                  fontFamily: "var(--font-display)",
                  fontSize: 28,
                  fontWeight: 600,
                  color: isSel ? "var(--accent)" : "var(--ink-3)",
                  letterSpacing: "-0.02em",
                  lineHeight: 1,
                  fontVariantNumeric: "tabular-nums",
                }}
              >
                {r.rank.toString().padStart(2, "0")}
              </div>
              <div>
                <div style={{ display: "flex", alignItems: "baseline", gap: 8, flexWrap: "wrap" }}>
                  <span style={{ fontWeight: 500, fontSize: 14, color: "var(--ink)" }}>
                    {r.headline || r.text?.slice(0, 80) || r.idea_id}
                  </span>
                  <span
                    style={{
                      fontFamily: "var(--font-mono)",
                      fontSize: 11,
                      color: "var(--ink-3)",
                    }}
                  >
                    {r.idea_id}
                  </span>
                </div>
                {r.text && (
                  <p
                    style={{
                      fontSize: 12,
                      color: "var(--ink-2)",
                      marginTop: 4,
                      lineHeight: 1.5,
                      maxWidth: 540,
                    }}
                  >
                    {r.text}
                  </p>
                )}
                <div style={{ display: "flex", gap: 12, marginTop: 8, flexWrap: "wrap" }}>
                  {stakes.map((s) => (
                    <div
                      key={s.id}
                      style={{ display: "flex", alignItems: "center", gap: 5 }}
                    >
                      <span
                        style={{
                          fontSize: 10,
                          color: "var(--ink-3)",
                          textTransform: "uppercase",
                          letterSpacing: ".06em",
                          width: 44,
                        }}
                      >
                        {s.id.slice(0, 3)}
                      </span>
                      <div
                        style={{
                          width: 60,
                          height: 4,
                          background: "var(--surface-3)",
                          borderRadius: 2,
                          overflow: "hidden",
                        }}
                      >
                        <div
                          style={{
                            width: `${s.v * 100}%`,
                            height: "100%",
                            background: isSel ? "var(--accent)" : "var(--ink)",
                            transition: "width var(--dur-base) var(--ease-out-expo)",
                          }}
                        />
                      </div>
                      <span
                        className="tnum"
                        style={{
                          fontFamily: "var(--font-mono)",
                          fontSize: 10,
                          color: "var(--ink-2)",
                          width: 28,
                        }}
                      >
                        {s.v.toFixed(2)}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
              <div style={{ textAlign: "right" }}>
                <div
                  className="tnum"
                  style={{
                    fontFamily: "var(--font-display)",
                    fontSize: 22,
                    fontWeight: 600,
                    letterSpacing: "-0.01em",
                    color: isSel ? "var(--accent)" : "var(--ink)",
                  }}
                >
                  {r.score.toFixed(2)}
                </div>
                <div
                  style={{
                    fontSize: 10,
                    color: "var(--ink-3)",
                    textTransform: "uppercase",
                    letterSpacing: ".06em",
                  }}
                >
                  score
                </div>
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}

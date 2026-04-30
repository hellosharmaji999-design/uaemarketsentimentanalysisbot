"use client";

export type InsightsProps = {
  insights: string[];
  watchOuts: string[];
};

export function Insights({ insights, watchOuts }: InsightsProps) {
  return (
    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
      <div className="card flush">
        <div className="card-hd">
          <div className="card-hd-title">Key insights</div>
          <span style={{ fontSize: 11, color: "var(--ink-3)", fontFamily: "var(--font-mono)" }}>
            {insights.length}
          </span>
        </div>
        <ol style={{ listStyle: "none", margin: 0, padding: "8px 0" }}>
          {insights.length === 0 && (
            <li style={{ padding: "16px 24px", fontSize: 12, color: "var(--ink-3)" }}>
              waiting for synthesis…
            </li>
          )}
          {insights.map((s, i) => (
            <li
              key={i}
              style={{
                display: "grid",
                gridTemplateColumns: "32px 1fr",
                gap: 8,
                padding: "10px 24px",
              }}
            >
              <span
                className="tnum"
                style={{
                  fontFamily: "var(--font-mono)",
                  fontSize: 11,
                  color: "var(--ink-3)",
                }}
              >
                {(i + 1).toString().padStart(2, "0")}
              </span>
              <p style={{ fontSize: 13, color: "var(--ink)", lineHeight: 1.55, margin: 0 }}>
                {s}
              </p>
            </li>
          ))}
        </ol>
      </div>
      <div
        className="card flush"
        style={{ borderColor: "rgba(184,134,46,.3)", background: "var(--warn-tint)" }}
      >
        <div
          className="card-hd"
          style={{ borderBottomColor: "rgba(184,134,46,.25)" }}
        >
          <div className="card-hd-title" style={{ color: "var(--warn)" }}>
            Watch-outs
          </div>
          <span
            style={{
              fontSize: 11,
              color: "var(--warn)",
              fontFamily: "var(--font-mono)",
            }}
          >
            {watchOuts.length} flag{watchOuts.length === 1 ? "" : "s"}
          </span>
        </div>
        <ol style={{ listStyle: "none", margin: 0, padding: "8px 0" }}>
          {watchOuts.length === 0 && (
            <li style={{ padding: "16px 24px", fontSize: 12, color: "var(--ink-3)" }}>
              none flagged
            </li>
          )}
          {watchOuts.map((s, i) => (
            <li
              key={i}
              style={{
                display: "grid",
                gridTemplateColumns: "32px 1fr",
                gap: 8,
                padding: "10px 24px",
              }}
            >
              <span
                style={{
                  fontFamily: "var(--font-mono)",
                  fontSize: 11,
                  color: "var(--warn)",
                }}
              >
                !
              </span>
              <p style={{ fontSize: 13, color: "var(--ink)", lineHeight: 1.55, margin: 0 }}>
                {s}
              </p>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}

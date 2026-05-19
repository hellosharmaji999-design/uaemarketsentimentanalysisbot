// runs.jsx — Runs index (table)

function Runs({ onOpen, onNew }) {
  const rows = window.SIM.RUNS_LIST;
  return (
    <div className="page">
      <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between" }}>
        <div>
          <div className="eyebrow">Runs</div>
          <h1 style={{ fontSize: 32, fontWeight: 600, letterSpacing: "-0.02em", marginTop: 8 }}>
            All pipeline runs
          </h1>
          <p style={{ fontSize: 14, color: "var(--ink-2)", marginTop: 6 }}>
            <span className="tnum">{rows.length}</span> runs · click any row to view stages, ranked report, segment grid, and map.
          </p>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <button className="btn">Export</button>
          <button className="btn primary" onClick={onNew}>+ New brief</button>
        </div>
      </div>

      {/* Filters bar */}
      <div style={{ display: "flex", gap: 8, alignItems: "center", marginTop: 24, paddingBottom: 14, borderBottom: "1px solid var(--hairline)" }}>
        {["All", "Complete", "Running", "Failed"].map((t, i) => (
          <button key={t} className={`chip ${i === 0 ? "active" : ""}`}>{t}</button>
        ))}
        <div style={{ width: 1, height: 18, background: "var(--hairline)", margin: "0 4px" }} />
        <button className="chip">Mode: any</button>
        <button className="chip">Last 7 days</button>
        <div style={{ flex: 1 }} />
        <input className="input" placeholder="Search by id or brief…"
               style={{ width: 280, padding: "7px 12px", fontSize: 13 }} />
      </div>

      {/* Table */}
      <div className="card flush" style={{ marginTop: 16, overflow: "hidden" }}>
        <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
          <thead>
            <tr style={{ background: "var(--surface-2)", borderBottom: "1px solid var(--hairline)" }}>
              {["Run", "Brief", "Mode", "Status", "Validation", "Cost (USD)", "Created"].map((h, i) => (
                <th key={h}
                  className={i === 5 ? "num" : ""}
                  style={{
                    padding: "10px 16px",
                    textAlign: i === 5 ? "right" : "left",
                    fontSize: 11, fontWeight: 500, textTransform: "uppercase",
                    letterSpacing: ".08em", color: "var(--ink-2)",
                  }}>
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={r.id}
                  onClick={() => onOpen(r.id)}
                  style={{
                    borderBottom: i === rows.length - 1 ? "none" : "1px solid var(--hairline-2)",
                    cursor: "default",
                  }}
                  onMouseEnter={e => e.currentTarget.style.background = "var(--surface-2)"}
                  onMouseLeave={e => e.currentTarget.style.background = ""}>
                <td style={{ padding: "12px 16px" }}>
                  <span style={{ fontFamily: "var(--font-mono)", fontSize: 12, color: "var(--ink)" }}>{r.id}</span>
                </td>
                <td style={{ padding: "12px 16px", maxWidth: 380, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                  {r.brief}
                </td>
                <td style={{ padding: "12px 16px" }}>
                  <span style={{ fontSize: 12, color: "var(--ink-2)", fontFamily: "var(--font-mono)" }}>{r.mode}</span>
                </td>
                <td style={{ padding: "12px 16px" }}>
                  <StatusPill status={r.status} />
                </td>
                <td style={{ padding: "12px 16px" }}>
                  <span style={{ fontSize: 12, color: "var(--ink-2)" }}>{r.validation}</span>
                </td>
                <td className="num tnum" style={{
                  padding: "12px 16px", textAlign: "right",
                  fontFamily: "var(--font-mono)", color: "var(--ink-2)",
                }}>
                  ${r.cost.toFixed(4)}
                </td>
                <td style={{ padding: "12px 16px", color: "var(--ink-2)", fontSize: 12 }}>
                  {r.created}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

window.Runs = Runs;

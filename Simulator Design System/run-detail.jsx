// run-detail.jsx — Run detail with split-pane verdict + viz

const { useState: uS, useMemo: uM } = React;

// ─── Stakes radar/petal — custom viz showing 4 stakes per ranked idea ───
function StakeRadar({ ideaIdx, selected, onSelect }) {
  // 4 stakes around a small circle. Each idea gets its own glyph in the legend.
  const stakes = window.SIM.STAKES;
  const r = window.SIM.rng(101 + ideaIdx * 17);
  const vals = stakes.map(() => 0.18 + r() * 0.7);
  const cx = 90, cy = 90, R = 62;
  const pts = stakes.map((s, i) => {
    const a = (i / 4) * Math.PI * 2 - Math.PI / 2;
    const v = vals[i];
    return [cx + Math.cos(a) * R * v, cy + Math.sin(a) * R * v];
  });
  const path = pts.map((p, i) => `${i === 0 ? "M" : "L"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ") + "Z";
  return (
    <svg viewBox="0 0 180 180" style={{ width: "100%", height: 180, display: "block" }}>
      {[1, .75, .5, .25].map(k => (
        <circle key={k} cx={cx} cy={cy} r={R * k} fill="none" stroke="var(--hairline)" strokeWidth="1" />
      ))}
      {stakes.map((s, i) => {
        const a = (i / 4) * Math.PI * 2 - Math.PI / 2;
        return <line key={s} x1={cx} y1={cy} x2={cx + Math.cos(a) * R} y2={cy + Math.sin(a) * R}
                     stroke="var(--hairline)" strokeWidth="1" />;
      })}
      <path d={path} fill="var(--accent)" fillOpacity="0.15"
            stroke="var(--accent)" strokeWidth="1.5" strokeLinejoin="round" />
      {pts.map((p, i) => (
        <circle key={i} cx={p[0]} cy={p[1]} r="3" fill="var(--accent)" />
      ))}
      {stakes.map((s, i) => {
        const a = (i / 4) * Math.PI * 2 - Math.PI / 2;
        const x = cx + Math.cos(a) * (R + 14);
        const y = cy + Math.sin(a) * (R + 14);
        return (
          <text key={s} x={x} y={y} textAnchor="middle" dominantBaseline="middle"
            fontSize="10" fill="var(--ink-2)"
            style={{ fontFamily: "var(--font-text)", letterSpacing: ".04em", textTransform: "uppercase" }}>
            {s}
          </text>
        );
      })}
    </svg>
  );
}

// ─── Verdict / ranked ideas hero ───
function Verdict({ selected, onSelect }) {
  const ranked = window.SIM.RANKED;
  return (
    <div className="card flush">
      <div className="card-hd">
        <div className="card-hd-title">Verdict · ranked ideas</div>
        <span className="pill live"><span className="dot" />High confidence · 0.82</span>
      </div>
      <ol style={{ listStyle: "none", margin: 0, padding: 0 }}>
        {ranked.map((r, i) => {
          const isSel = selected === r.idea_id;
          return (
            <li key={r.idea_id}
                onClick={() => onSelect(r.idea_id)}
                style={{
                  display: "grid",
                  gridTemplateColumns: "44px 1fr 60px",
                  gap: 16, alignItems: "center",
                  padding: "16px 24px",
                  borderBottom: i === ranked.length - 1 ? "none" : "1px solid var(--hairline-2)",
                  background: isSel ? "var(--accent-tint)" : "transparent",
                  borderLeft: `3px solid ${isSel ? "var(--accent)" : "transparent"}`,
                  cursor: "default",
                  transition: "background var(--dur-fast) var(--ease-out)",
                }}>
              <div style={{
                fontFamily: "var(--font-display)",
                fontSize: 28, fontWeight: 600,
                color: isSel ? "var(--accent)" : "var(--ink-3)",
                letterSpacing: "-0.02em", lineHeight: 1,
                fontVariantNumeric: "tabular-nums",
              }}>{r.rank.toString().padStart(2, "0")}</div>
              <div>
                <div style={{ display: "flex", alignItems: "baseline", gap: 8 }}>
                  <span style={{ fontWeight: 500, fontSize: 14, color: "var(--ink)" }}>{r.headline}</span>
                  <span style={{ fontFamily: "var(--font-mono)", fontSize: 11, color: "var(--ink-3)" }}>{r.idea_id}</span>
                </div>
                {r.text && (
                  <p style={{ fontSize: 12, color: "var(--ink-2)", marginTop: 4, lineHeight: 1.5, maxWidth: 540 }}>{r.text}</p>
                )}
                {/* mini stakes bars */}
                <div style={{ display: "flex", gap: 12, marginTop: 8 }}>
                  {window.SIM.STAKES.map((s, j) => {
                    const rng2 = window.SIM.rng(7 * (i+1) + j * 3);
                    const v = 0.15 + rng2() * 0.7;
                    return (
                      <div key={s} style={{ display: "flex", alignItems: "center", gap: 5 }}>
                        <span style={{ fontSize: 10, color: "var(--ink-3)", textTransform: "uppercase", letterSpacing: ".06em", width: 44 }}>{s.slice(0,3)}</span>
                        <div style={{ width: 60, height: 4, background: "var(--surface-3)", borderRadius: 2, overflow: "hidden" }}>
                          <div style={{ width: `${v*100}%`, height: "100%", background: isSel ? "var(--accent)" : "var(--ink)" }} />
                        </div>
                        <span className="tnum" style={{ fontFamily: "var(--font-mono)", fontSize: 10, color: "var(--ink-2)", width: 22 }}>{v.toFixed(2)}</span>
                      </div>
                    );
                  })}
                </div>
              </div>
              <div style={{ textAlign: "right" }}>
                <div className="tnum" style={{
                  fontFamily: "var(--font-display)", fontSize: 22, fontWeight: 600,
                  letterSpacing: "-0.01em",
                  color: isSel ? "var(--accent)" : "var(--ink)",
                }}>{r.score.toFixed(2)}</div>
                <div style={{ fontSize: 10, color: "var(--ink-3)", textTransform: "uppercase", letterSpacing: ".06em" }}>score</div>
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}

// ─── Pipeline progress strip (collapsed top) ───
function PipelineStrip() {
  const stages = [
    ["01", "Generate",     "complete", "1.2s",  "$0.034"],
    ["02", "Adversarial",  "complete", "8.7s",  "$0.118"],
    ["03", "Stakes",       "complete", "14.3s", "$0.196"],
    ["04", "Equilibrium",  "complete", "9.1s",  "$0.082"],
    ["05", "Synthesis",    "complete", "4.6s",  "$0.052"],
  ];
  return (
    <div className="card flush" style={{ display: "flex", alignItems: "stretch" }}>
      {stages.map((s, i) => (
        <div key={s[0]} style={{
          flex: 1, padding: "12px 18px",
          borderRight: i === stages.length - 1 ? "none" : "1px solid var(--hairline)",
          display: "flex", flexDirection: "column", gap: 4,
        }}>
          <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <span style={{ fontFamily: "var(--font-mono)", fontSize: 11, color: "var(--ink-3)" }}>{s[0]}</span>
            <span style={{ fontSize: 13, fontWeight: 500 }}>{s[1]}</span>
            <span style={{ marginLeft: "auto", width: 6, height: 6, borderRadius: 3,
              background: s[2] === "complete" ? "var(--pos)" : "var(--info)" }} />
          </div>
          <div className="tnum" style={{ fontFamily: "var(--font-mono)", fontSize: 11, color: "var(--ink-2)", display: "flex", justifyContent: "space-between" }}>
            <span>{s[3]}</span>
            <span>{s[4]}</span>
          </div>
        </div>
      ))}
    </div>
  );
}

// ─── Heatmap — nationality × archetype, with multiple styles ───
function Heatmap({ stake, ideaId, style = "grid", onCell }) {
  const nats = window.SIM.NATIONALITIES;
  const arch = window.SIM.ARCHETYPES;
  const seed = (ideaId || "").charCodeAt(5) || 7;
  const data = uM(() => {
    const r = window.SIM.rng(seed * 7 + window.SIM.STAKES.indexOf(stake));
    return nats.map(() => arch.map(() => Math.max(0, Math.min(1, r() * 0.85))));
  }, [stake, ideaId]);

  const ramp = ["--sent-1","--sent-2","--sent-3","--sent-4","--sent-5","--sent-6","--sent-7"];
  const colorFor = v => {
    if (v < 0.04) return "var(--surface-2)";
    const idx = Math.min(6, Math.floor(v * 7));
    return `var(${ramp[idx]})`;
  };

  if (style === "grid") {
    return (
      <div style={{ overflowX: "auto" }}>
        <table style={{ width: "100%", borderCollapse: "separate", borderSpacing: 2, fontSize: 11 }}>
          <thead>
            <tr>
              <th style={{ padding: "4px 8px", textAlign: "left", color: "var(--ink-3)", fontWeight: 500, fontSize: 10, textTransform: "uppercase", letterSpacing: ".06em" }}>Nationality \ Archetype</th>
              {arch.map(a => (
                <th key={a.id} style={{ padding: "4px 8px", textAlign: "center", color: "var(--ink-2)", fontWeight: 500, fontSize: 10 }}>{a.label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {nats.map((n, i) => (
              <tr key={n.id}>
                <td style={{ padding: "4px 8px", color: "var(--ink)", fontSize: 12 }}>{n.label}</td>
                {arch.map((a, j) => {
                  const v = data[i][j];
                  return (
                    <td key={a.id}
                      onClick={() => onCell?.(n, a)}
                      className="tnum"
                      style={{
                        background: colorFor(v),
                        color: v > 0.55 ? "white" : "var(--ink)",
                        textAlign: "right",
                        padding: "8px 10px",
                        borderRadius: 3,
                        fontFamily: "var(--font-mono)",
                        fontSize: 11,
                        cursor: "default",
                      }}>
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

  if (style === "ridgeline") {
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 4, padding: "8px 4px" }}>
        {nats.map((n, i) => (
          <div key={n.id} style={{ display: "grid", gridTemplateColumns: "180px 1fr 50px", alignItems: "center", gap: 12 }}>
            <div style={{ fontSize: 12, color: "var(--ink)" }}>{n.label}</div>
            <svg viewBox="0 0 200 28" preserveAspectRatio="none" style={{ width: "100%", height: 28 }}>
              {(() => {
                const vs = data[i];
                const N = 80;
                const r = window.SIM.rng(seed + i * 3);
                const ys = Array.from({length: N}, (_, k) => {
                  const x = k / (N-1);
                  // sum of gaussians centered at each archetype peak
                  let y = 0;
                  vs.forEach((v, j) => {
                    const c = (j + 0.5) / vs.length;
                    y += v * Math.exp(-((x-c)**2) * 80);
                  });
                  return y + r() * 0.02;
                });
                const max = Math.max(...ys, 0.01);
                const norm = ys.map(y => 26 - (y/max) * 24);
                const path = "M0," + norm[0].toFixed(1) +
                  norm.map((y, k) => " L" + (k * 200/(N-1)).toFixed(1) + "," + y.toFixed(1)).join("") +
                  " L200,28 L0,28 Z";
                return (
                  <>
                    <path d={path} fill="var(--accent)" fillOpacity="0.15" stroke="var(--accent)" strokeWidth="1" />
                  </>
                );
              })()}
            </svg>
            <div className="tnum" style={{ fontFamily: "var(--font-mono)", fontSize: 11, color: "var(--ink-2)", textAlign: "right" }}>
              {(data[i].reduce((s,v)=>s+v,0) / data[i].length).toFixed(2)}
            </div>
          </div>
        ))}
      </div>
    );
  }

  // small multiples
  return (
    <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 8 }}>
      {nats.map((n, i) => (
        <div key={n.id} style={{ border: "1px solid var(--hairline)", borderRadius: 6, padding: 10 }}>
          <div style={{ fontSize: 11, color: "var(--ink-2)", marginBottom: 6 }}>{n.label}</div>
          <div style={{ display: "flex", alignItems: "flex-end", height: 36, gap: 3 }}>
            {arch.map((a, j) => {
              const v = data[i][j];
              return (
                <div key={a.id} title={`${a.label}: ${v.toFixed(2)}`}
                  style={{
                    flex: 1,
                    height: `${4 + v*32}px`,
                    background: colorFor(v),
                    borderRadius: 1,
                  }} />
              );
            })}
          </div>
        </div>
      ))}
    </div>
  );
}

// ─── UAE map (3 styles) ───
const EMIRATES_STYLIZED = [
  { id: "abu_dhabi", label: "Abu Dhabi",        d: "M 20 200 L 20 300 L 360 300 L 380 240 L 360 200 L 300 175 L 230 165 L 170 150 L 110 175 Z", lx: 180, ly: 250 },
  { id: "dubai", label: "Dubai",                d: "M 230 165 L 300 175 L 360 200 L 320 145 L 285 135 L 250 145 Z", lx: 285, ly: 165 },
  { id: "sharjah", label: "Sharjah",            d: "M 250 145 L 285 135 L 320 145 L 355 110 L 360 80 L 330 60 L 300 75 L 285 95 Z", lx: 310, ly: 105 },
  { id: "northern_emirates", label: "Northern Emirates", d: "M 300 75 L 330 60 L 360 80 L 400 50 L 410 25 L 380 5 L 340 5 L 310 35 Z", lx: 365, ly: 35 },
];

function UAEMap({ scoreByEmirate, mapStyle = "stylized", onSelect, metricLabel }) {
  const ramp = ["--sent-1","--sent-2","--sent-3","--sent-4","--sent-5","--sent-6","--sent-7"];
  const colorFor = v => {
    if (v < 0.04) return "var(--surface-2)";
    const idx = Math.min(6, Math.floor(v * 7));
    return `var(${ramp[idx]})`;
  };

  if (mapStyle === "abstract") {
    // abstract: 7 emirate cells as a horizontal strip
    return (
      <div>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(7, 1fr)", gap: 4 }}>
          {window.SIM.EMIRATES.map(e => {
            const v = scoreByEmirate[e.id] ?? Math.random() * 0.6;
            return (
              <div key={e.id}
                onClick={() => onSelect?.(e.id)}
                style={{
                  background: colorFor(v),
                  padding: "16px 10px 12px",
                  borderRadius: 4,
                  cursor: "default",
                }}>
                <div style={{ fontSize: 10, color: v > 0.55 ? "rgba(255,255,255,.85)" : "var(--ink-2)", letterSpacing: ".06em", textTransform: "uppercase" }}>{e.short}</div>
                <div className="tnum" style={{
                  fontFamily: "var(--font-display)", fontSize: 22, fontWeight: 600,
                  color: v > 0.55 ? "white" : "var(--ink)", marginTop: 6, letterSpacing: "-0.01em",
                }}>{v.toFixed(2)}</div>
                <div style={{ fontSize: 10, color: v > 0.55 ? "rgba(255,255,255,.7)" : "var(--ink-3)", marginTop: 2 }}>{e.label}</div>
              </div>
            );
          })}
        </div>
        <div style={{ marginTop: 10, fontSize: 11, color: "var(--ink-3)" }}>filled by {metricLabel}</div>
      </div>
    );
  }

  if (mapStyle === "accurate") {
    // simplified 'accurate' — same 4 polygons but cleaner outlines, plus
    // tiny markers for the 3 northern emirates aggregated
    return (
      <svg viewBox="0 0 430 320" style={{ width: "100%", height: 280 }}>
        <defs>
          <pattern id="grid" width="20" height="20" patternUnits="userSpaceOnUse">
            <path d="M 20 0 L 0 0 0 20" fill="none" stroke="var(--hairline-2)" strokeWidth="0.5" />
          </pattern>
        </defs>
        <rect width="430" height="320" fill="url(#grid)" />
        {EMIRATES_STYLIZED.map(p => {
          const v = scoreByEmirate[p.id] ?? Math.random() * 0.7;
          return (
            <g key={p.id} onClick={() => onSelect?.(p.id)} style={{ cursor: "default" }}>
              <path d={p.d} fill={colorFor(v)} stroke="var(--ink)" strokeWidth="0.75" opacity="0.95" />
              <text x={p.lx} y={p.ly} textAnchor="middle" fontSize="11" fontWeight="500" fill={v > 0.55 ? "white" : "var(--ink)"}>{p.label}</text>
              <text x={p.lx} y={p.ly + 14} textAnchor="middle" fontSize="11" fill={v > 0.55 ? "rgba(255,255,255,.85)" : "var(--ink-2)"} style={{ fontFamily: "var(--font-mono)" }}>{v.toFixed(2)}</text>
            </g>
          );
        })}
      </svg>
    );
  }

  // stylized
  return (
    <svg viewBox="0 0 430 320" style={{ width: "100%", height: 280 }}>
      {EMIRATES_STYLIZED.map(p => {
        const v = scoreByEmirate[p.id] ?? Math.random() * 0.7;
        return (
          <g key={p.id} onClick={() => onSelect?.(p.id)} style={{ cursor: "default" }}>
            <path d={p.d} fill={colorFor(v)} stroke="var(--hairline-strong)" strokeWidth="1" />
            <text x={p.lx} y={p.ly} textAnchor="middle" fontSize="11" fontWeight="500" fill={v > 0.55 ? "white" : "var(--ink)"}>{p.label}</text>
            <text x={p.lx} y={p.ly + 13} textAnchor="middle" fontSize="10" fill={v > 0.55 ? "rgba(255,255,255,.85)" : "var(--ink-2)"} style={{ fontFamily: "var(--font-mono)" }}>{v.toFixed(2)}</text>
          </g>
        );
      })}
    </svg>
  );
}

// ─── Agent inspector drawer ───
function AgentDrawer({ open, filter, onClose }) {
  const r = window.SIM.rng(11);
  const agents = uM(() => Array.from({ length: 9 }, (_, i) => ({
    id: "ag_" + (1000 + Math.floor(r() * 8999)).toString(16),
    nat: window.SIM.NATIONALITIES[Math.floor(r() * 7)].label,
    arch: window.SIM.ARCHETYPES[Math.floor(r() * 6)].label,
    emirate: window.SIM.EMIRATES[Math.floor(r() * 7)].label,
    income: ["AED 8–15K", "AED 15–30K", "AED 30–60K", "AED 60K+"][Math.floor(r() * 4)],
    lang: ["English", "Arabic (Khaleeji)", "Hindi/Urdu", "Tagalog", "Malayalam"][Math.floor(r() * 5)],
  })), [open]);

  const [sel, setSel] = uS(0);
  if (!open) return null;
  const a = agents[sel];

  return (
    <>
      <div onClick={onClose} style={{
        position: "fixed", inset: 0, background: "rgba(10,10,10,0.32)",
        backdropFilter: "blur(2px)",
        zIndex: 40, animation: "fadeIn .2s",
      }} />
      <aside style={{
        position: "fixed", top: 0, right: 0, bottom: 0, width: 540,
        background: "var(--surface)", boxShadow: "var(--sh-4)",
        zIndex: 41, display: "flex", flexDirection: "column",
        borderLeft: "1px solid var(--hairline)",
      }}>
        <div style={{ padding: "16px 20px", borderBottom: "1px solid var(--hairline)", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <div>
            <div className="eyebrow">Agent inspector</div>
            <div style={{ fontWeight: 500, fontSize: 14, marginTop: 4 }}>{filter?.title || "Sample agents"}</div>
          </div>
          <button className="btn ghost" onClick={onClose}>Close ✕</button>
        </div>
        <div style={{ display: "grid", gridTemplateColumns: "200px 1fr", flex: 1, minHeight: 0 }}>
          <ul className="scroll" style={{ borderRight: "1px solid var(--hairline)", overflowY: "auto", listStyle: "none", margin: 0, padding: 0, background: "var(--surface-2)" }}>
            {agents.map((g, i) => (
              <li key={g.id} onClick={() => setSel(i)}
                  style={{ padding: "10px 14px", borderBottom: "1px solid var(--hairline-2)",
                    background: sel === i ? "var(--surface)" : "transparent",
                    borderLeft: `3px solid ${sel === i ? "var(--accent)" : "transparent"}`,
                    cursor: "default",
                  }}>
                <div style={{ fontFamily: "var(--font-mono)", fontSize: 11, color: "var(--ink-3)" }}>{g.id}</div>
                <div style={{ fontSize: 12, color: "var(--ink)", marginTop: 2 }}>{g.nat}</div>
                <div style={{ fontSize: 11, color: "var(--ink-2)" }}>{g.emirate} · {g.lang}</div>
              </li>
            ))}
          </ul>
          <div className="scroll" style={{ overflowY: "auto", padding: 24 }}>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginBottom: 16 }}>
              {[a.nat, a.arch, a.emirate, a.income, a.lang].map(t => (
                <span key={t} style={{
                  fontSize: 11, padding: "3px 8px",
                  background: "var(--surface-2)", borderRadius: 3, color: "var(--ink-2)",
                  fontFamily: "var(--font-mono)",
                }}>{t}</span>
              ))}
            </div>
            <h3 style={{ fontSize: 16, fontWeight: 600, letterSpacing: "-0.01em", marginBottom: 12 }}>Persona narrative</h3>
            <p style={{ fontSize: 13, color: "var(--ink)", lineHeight: 1.65 }}>
              {a.nat === "Filipino / SE Asian" ? "Cris is a 34-year-old nurse who's been in the UAE for seven years, currently working at a private clinic in Sharjah. He shares a 2-bedroom flat in Al Nahda with his sister and two flatmates and sends a third of his salary home to Cebu every payday." :
               a.nat === "Emirati" ? "Mohammed is a 41-year-old senior analyst at a federal authority in Abu Dhabi. He drives a 2024 Patrol, owns a villa in Khalifa City, and is renewing motor + home cover for his immediate family for the third year in a row." :
               "Anjali, 29, moved to Dubai from Kerala on a marketing role two years ago. She rents a studio in JLT, splits a Careem family account with her sister in Sharjah, and recently switched health providers after a frustrating claims experience."}
            </p>
            <h4 style={{ fontSize: 13, fontWeight: 500, color: "var(--ink-2)", textTransform: "uppercase", letterSpacing: ".06em", marginTop: 22, marginBottom: 8 }}>How they vote</h4>
            <div style={{ display: "grid", gridTemplateColumns: "100px 1fr 40px", gap: 8, fontSize: 12 }}>
              {window.SIM.STAKES.map((s, i) => {
                const v = 0.2 + window.SIM.rng(i + sel*3)() * 0.7;
                return (
                  <React.Fragment key={s}>
                    <div style={{ color: "var(--ink-2)", textTransform: "capitalize" }}>{s}</div>
                    <div style={{ height: 6, background: "var(--surface-2)", borderRadius: 3, alignSelf: "center", overflow: "hidden" }}>
                      <div style={{ width: `${v*100}%`, height: "100%", background: "var(--accent)" }} />
                    </div>
                    <div className="tnum" style={{ fontFamily: "var(--font-mono)", color: "var(--ink-2)", textAlign: "right" }}>{v.toFixed(2)}</div>
                  </React.Fragment>
                );
              })}
            </div>
          </div>
        </div>
      </aside>
    </>
  );
}

// ─── Insights / watch-outs ───
function Insights() {
  return (
    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
      <div className="card flush">
        <div className="card-hd"><div className="card-hd-title">Key insights</div></div>
        <ol style={{ listStyle: "none", margin: 0, padding: "8px 0" }}>
          {window.SIM.KEY_INSIGHTS.map((s, i) => (
            <li key={i} style={{ display: "grid", gridTemplateColumns: "32px 1fr", gap: 8, padding: "10px 24px" }}>
              <span className="tnum" style={{ fontFamily: "var(--font-mono)", fontSize: 11, color: "var(--ink-3)" }}>{(i+1).toString().padStart(2, "0")}</span>
              <p style={{ fontSize: 13, color: "var(--ink)", lineHeight: 1.55, margin: 0 }}>{s}</p>
            </li>
          ))}
        </ol>
      </div>
      <div className="card flush" style={{ borderColor: "rgba(184,134,46,.3)", background: "var(--warn-tint)" }}>
        <div className="card-hd" style={{ borderBottomColor: "rgba(184,134,46,.25)" }}>
          <div className="card-hd-title" style={{ color: "var(--warn)" }}>Watch-outs</div>
          <span style={{ fontSize: 11, color: "var(--warn)", fontFamily: "var(--font-mono)" }}>{window.SIM.WATCH_OUTS.length} flags</span>
        </div>
        <ol style={{ listStyle: "none", margin: 0, padding: "8px 0" }}>
          {window.SIM.WATCH_OUTS.map((s, i) => (
            <li key={i} style={{ display: "grid", gridTemplateColumns: "32px 1fr", gap: 8, padding: "10px 24px" }}>
              <span style={{ fontFamily: "var(--font-mono)", fontSize: 11, color: "var(--warn)" }}>!</span>
              <p style={{ fontSize: 13, color: "var(--ink)", lineHeight: 1.55, margin: 0 }}>{s}</p>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}

// ─── Main RunDetail composition ───
function RunDetail({ runId, layout = "split", heatStyle = "grid", mapStyle = "stylized" }) {
  const [selectedIdea, setSelectedIdea] = uS("idea_03");
  const [stake, setStake] = uS("action");
  const [drawer, setDrawer] = uS(null);

  const run = window.SIM.RUNS_LIST.find(r => r.id === runId) || window.SIM.RUNS_LIST[0];
  const top = window.SIM.RANKED.find(r => r.idea_id === selectedIdea) || window.SIM.RANKED[0];

  // emirate scores derived from idea/stake (placeholder via rng)
  const emirateScores = uM(() => {
    const seed = (selectedIdea.charCodeAt(5) || 7) * 13 + window.SIM.STAKES.indexOf(stake);
    const r = window.SIM.rng(seed);
    return Object.fromEntries(window.SIM.EMIRATES.map(e => [e.id, 0.1 + r() * 0.8]));
  }, [selectedIdea, stake]);

  const StakeTabs = (
    <div style={{ display: "flex", gap: 2, padding: 3, background: "var(--surface-2)", borderRadius: 6, border: "1px solid var(--hairline)" }}>
      {window.SIM.STAKES.map(s => (
        <button key={s} onClick={() => setStake(s)}
          className="btn"
          style={{
            background: stake === s ? "var(--surface)" : "transparent",
            border: "none",
            boxShadow: stake === s ? "var(--sh-1)" : "none",
            padding: "5px 12px", fontSize: 12, textTransform: "capitalize",
          }}>{s}</button>
      ))}
    </div>
  );

  const HeatStyleTabs = null; // controlled by tweaks

  return (
    <div className="page" style={{ paddingTop: 24 }}>
      {/* Run header */}
      <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: 24, marginBottom: 20 }}>
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <span className="eyebrow">Run</span>
            <span style={{ fontFamily: "var(--font-mono)", fontSize: 12, color: "var(--ink-2)" }}>{run.id}</span>
            <StatusPill status={run.status} />
          </div>
          <h1 style={{ fontSize: 28, fontWeight: 600, letterSpacing: "-0.02em", marginTop: 10, maxWidth: 720, lineHeight: 1.2 }}>
            {run.brief}
          </h1>
          <div style={{ display: "flex", gap: 18, marginTop: 12, fontSize: 12, color: "var(--ink-2)" }}>
            <span>Mode · <strong style={{ color: "var(--ink)", fontWeight: 500 }}>{run.mode}</strong></span>
            <span>Sample · <strong className="tnum" style={{ color: "var(--ink)", fontWeight: 500 }}>n=80</strong></span>
            <span>Rounds · <strong className="tnum" style={{ color: "var(--ink)", fontWeight: 500 }}>4</strong></span>
            <span>Duration · <strong className="tnum" style={{ color: "var(--ink)", fontWeight: 500 }}>37.9s</strong></span>
            <span>Cost · <strong className="tnum" style={{ color: "var(--ink)", fontWeight: 500, fontFamily: "var(--font-mono)" }}>${run.cost.toFixed(4)}</strong></span>
          </div>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <button className="btn">Re-run</button>
          <button className="btn">Export report</button>
          <button className="btn primary">Save brief</button>
        </div>
      </div>

      <PipelineStrip />

      {/* Hero grid */}
      <div style={{ display: "grid", gridTemplateColumns: layout === "split" ? "1.25fr 1fr" : "1fr", gap: 16, marginTop: 16 }}>
        <Verdict selected={selectedIdea} onSelect={setSelectedIdea} />
        {layout === "split" && (
          <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
            <div className="card flush">
              <div className="card-hd">
                <div className="card-hd-title">Stake profile · {top.headline}</div>
                <span style={{ fontFamily: "var(--font-mono)", fontSize: 11, color: "var(--ink-3)" }}>{top.idea_id}</span>
              </div>
              <div style={{ padding: "16px 24px" }}>
                <StakeRadar ideaIdx={top.rank} />
              </div>
            </div>
            <div className="card" style={{ background: "var(--surface-2)" }}>
              <div className="eyebrow" style={{ marginBottom: 6 }}>Confidence</div>
              <div style={{ display: "flex", alignItems: "baseline", gap: 8 }}>
                <span className="tnum" style={{ fontFamily: "var(--font-display)", fontSize: 44, fontWeight: 600, letterSpacing: "-0.02em", color: "var(--accent)" }}>0.82</span>
                <span style={{ fontSize: 13, color: "var(--ink-2)" }}>High · variance across nationalities is below 0.18 on the action stake.</span>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Geographic + heatmap row */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16, marginTop: 16 }}>
        <div className="card flush">
          <div className="card-hd">
            <div className="card-hd-title">Geographic resonance</div>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              {StakeTabs}
            </div>
          </div>
          <div style={{ padding: "20px 24px" }}>
            <UAEMap scoreByEmirate={emirateScores} mapStyle={mapStyle}
                    metricLabel={`${stake} share for ${selectedIdea}`}
                    onSelect={(e) => setDrawer({ title: `Sample agents in ${window.SIM.EMIRATES.find(x=>x.id===e)?.label}` })} />
          </div>
        </div>

        <div className="card flush">
          <div className="card-hd">
            <div className="card-hd-title">Segment grid · {stake} · {selectedIdea}</div>
            <span style={{ fontSize: 11, color: "var(--ink-3)" }}>click a cell for sample agents</span>
          </div>
          <div style={{ padding: 16 }}>
            <Heatmap stake={stake} ideaId={selectedIdea} style={heatStyle}
                     onCell={(n, a) => setDrawer({ title: `Sample ${n.label} · ${a.label} agents` })} />
          </div>
          {/* legend */}
          <div style={{ padding: "0 16px 14px", display: "flex", alignItems: "center", gap: 10, fontSize: 11, color: "var(--ink-3)" }}>
            <span>0</span>
            <div style={{ display: "flex", height: 6, flex: 1, borderRadius: 3, overflow: "hidden" }}>
              {["--sent-1","--sent-2","--sent-3","--sent-4","--sent-5","--sent-6","--sent-7"].map(c => (
                <div key={c} style={{ flex: 1, background: `var(${c})` }} />
              ))}
            </div>
            <span>1.0</span>
          </div>
        </div>
      </div>

      <div style={{ marginTop: 16 }}>
        <Insights />
      </div>

      {/* Footer meta */}
      <div style={{ display: "flex", gap: 24, marginTop: 24, paddingTop: 16, borderTop: "1px solid var(--hairline)", fontSize: 11, color: "var(--ink-3)", fontFamily: "var(--font-mono)" }}>
        <span>run: {run.id}</span>
        <span>created: {run.created}</span>
        <span>seed: 0xa3f29c81bd</span>
        <span>engine: synth-pop-v0.4</span>
        <span>llm: claude-haiku-4.5 / mock</span>
      </div>

      <AgentDrawer open={!!drawer} filter={drawer} onClose={() => setDrawer(null)} />
    </div>
  );
}

window.RunDetail = RunDetail;

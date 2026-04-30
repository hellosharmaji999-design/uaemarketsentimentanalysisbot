// brief.jsx — New brief composer

const { useState: useStateB } = React;

function Brief({ onRun }) {
  const [mode, setMode] = useStateB("reaction");
  const [campaign, setCampaign] = useStateB(window.SIM.PRESETS[0].text);
  const [goal, setGoal] = useStateB("Grow new motor-insurance customer acquisition among Filipino and South Asian working-class segments in Sharjah and the Northern Emirates over the next quarter.");
  const [brand, setBrand] = useStateB("Mid-tier UAE-based motor + home insurer. Brand voice: warm, slightly cheeky, family-first.");
  const [segments, setSegments] = useStateB([]);
  const [languages, setLanguages] = useStateB([]);
  const [topN, setTopN] = useStateB(6);
  const [sample, setSample] = useStateB(80);
  const [rounds, setRounds] = useStateB(4);
  const [network, setNetwork] = useStateB(50);

  const toggle = (list, val, set) => set(list.includes(val) ? list.filter(x => x !== val) : [...list, val]);

  return (
    <div className="page narrow">
      <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", marginBottom: 4 }}>
        <div className="eyebrow">Compose</div>
        <span style={{ fontSize: 12, color: "var(--ink-2)", fontFamily: "var(--font-mono)" }}>
          7 nationalities · 6 archetypes · 50K agents
        </span>
      </div>
      <h1 style={{ fontSize: 36, fontWeight: 600, letterSpacing: "-0.02em", marginTop: 8 }}>
        New brief
      </h1>
      <p style={{ fontSize: 15, color: "var(--ink-2)", marginTop: 8, maxWidth: 640 }}>
        Submit a campaign or a marketing goal. The engine runs all five pipeline stages
        — generate, adversarial, stakes, equilibrium, synthesis — against the synthetic
        UAE population and returns a ranked verdict with regional + segment evidence.
      </p>

      {/* Mode toggle */}
      <div style={{ display: "flex", gap: 4, padding: 4, background: "var(--surface-2)",
                    border: "1px solid var(--hairline)", borderRadius: "var(--r-3)",
                    marginTop: 28, width: "fit-content" }}>
        {[
          { id: "reaction", label: "Reaction", sub: "Judge a specific campaign" },
          { id: "generate", label: "Generate", sub: "20 ideas from a goal, ranked" },
        ].map(m => (
          <button key={m.id} onClick={() => setMode(m.id)}
            className="btn"
            style={{
              background: mode === m.id ? "var(--surface)" : "transparent",
              border: "none",
              boxShadow: mode === m.id ? "var(--sh-1)" : "none",
              padding: "8px 16px",
              flexDirection: "column", alignItems: "flex-start", gap: 1,
            }}>
            <span style={{ fontWeight: 500, fontSize: 13 }}>{m.label}</span>
            <span style={{ fontSize: 11, color: "var(--ink-2)" }}>{m.sub}</span>
          </button>
        ))}
      </div>

      {/* Main composer card */}
      <div className="card" style={{ marginTop: 20, padding: 0 }}>
        <div style={{ padding: "20px 24px 16px" }}>
          {mode === "reaction" ? (
            <div className="fld">
              <label className="fld-label">Campaign · what's being proposed</label>
              <textarea className="textarea" rows={3}
                value={campaign} onChange={e => setCampaign(e.target.value)} />
              <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginTop: 10 }}>
                <span style={{ fontSize: 11, color: "var(--ink-3)", marginRight: 4, alignSelf: "center" }}>PRESET</span>
                {window.SIM.PRESETS.map(p => (
                  <button key={p.label} className="chip"
                    onClick={() => setCampaign(p.text)}>{p.label}</button>
                ))}
              </div>
            </div>
          ) : (
            <>
              <div className="fld">
                <label className="fld-label">Marketing goal</label>
                <textarea className="textarea" rows={3}
                  value={goal} onChange={e => setGoal(e.target.value)} />
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: 10, marginTop: 12, fontSize: 13, color: "var(--ink-2)" }}>
                <span>Evaluate top</span>
                <input className="input" type="number" min={2} max={10} value={topN}
                  onChange={e => setTopN(+e.target.value || 6)}
                  style={{ width: 56, padding: "5px 8px", textAlign: "center" }} />
                <span>ideas downstream from a 20-idea pool</span>
              </div>
            </>
          )}
        </div>

        <div style={{ borderTop: "1px solid var(--hairline)" }} />

        {/* Brand context */}
        <div style={{ padding: "16px 24px" }}>
          <div className="fld">
            <label className="fld-label">Brand context · voice, positioning, jurisdiction</label>
            <textarea className="textarea" rows={2}
              value={brand} onChange={e => setBrand(e.target.value)} />
          </div>
        </div>

        <div style={{ borderTop: "1px solid var(--hairline)" }} />

        {/* Targeting */}
        <div style={{ padding: "16px 24px" }}>
          <div className="fld-label" style={{ marginBottom: 10 }}>Target segments</div>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
            {window.SIM.NATIONALITIES.map(n => (
              <button key={n.id}
                className={`chip ${segments.includes(n.id) ? "active" : ""}`}
                onClick={() => toggle(segments, n.id, setSegments)}>
                {n.label}
              </button>
            ))}
          </div>
          <div className="fld-label" style={{ marginTop: 18, marginBottom: 10 }}>Language constraints</div>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
            {window.SIM.LANGUAGES.map(l => (
              <button key={l}
                className={`chip ${languages.includes(l) ? "active" : ""}`}
                onClick={() => toggle(languages, l, setLanguages)}>
                {l.replace(/_/g, " ")}
              </button>
            ))}
          </div>
        </div>

        <div style={{ borderTop: "1px solid var(--hairline)" }} />

        {/* Engine knobs */}
        <div style={{ padding: "16px 24px", display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 16 }}>
          {[
            { label: "Sample size · n", v: sample,  set: setSample,  min: 20, max: 200, hint: "agents per stake vote" },
            { label: "Adversarial rounds", v: rounds, set: setRounds, min: 2,  max: 6,   hint: "until equilibrium" },
            { label: "Network size",   v: network, set: setNetwork,min: 10, max: 80,  hint: "social-graph fanout" },
          ].map(k => (
            <div key={k.label}>
              <div style={{ fontSize: 11, color: "var(--ink-2)", textTransform: "uppercase", letterSpacing: ".06em", marginBottom: 6 }}>{k.label}</div>
              <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <input type="range" min={k.min} max={k.max} value={k.v}
                  onChange={e => k.set(+e.target.value)}
                  style={{ flex: 1, accentColor: "var(--accent)" }} />
                <span className="tnum" style={{ fontFamily: "var(--font-mono)", fontSize: 13, minWidth: 28, textAlign: "right" }}>{k.v}</span>
              </div>
              <div style={{ fontSize: 11, color: "var(--ink-3)", marginTop: 4 }}>{k.hint}</div>
            </div>
          ))}
        </div>

        <div style={{ borderTop: "1px solid var(--hairline)" }} />

        {/* Submit */}
        <div style={{ padding: "16px 24px", display: "flex", alignItems: "center", justifyContent: "space-between", background: "var(--surface-2)" }}>
          <div style={{ fontSize: 12, color: "var(--ink-2)" }}>
            Estimated cost · <span className="tnum" style={{ fontFamily: "var(--font-mono)" }}>$0.42</span>
            <span style={{ color: "var(--ink-4)", margin: "0 8px" }}>·</span>
            duration · <span className="tnum" style={{ fontFamily: "var(--font-mono)" }}>~38s</span>
          </div>
          <button className="btn primary lg" onClick={onRun}>
            Run pipeline <span className="kbd">⌘ ⏎</span>
          </button>
        </div>
      </div>

      {/* Pipeline preview */}
      <div style={{ marginTop: 28 }}>
        <div className="eyebrow" style={{ marginBottom: 10 }}>Pipeline · 5 stages</div>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(5, 1fr)", gap: 8 }}>
          {[
            ["1","Generate","Produce ideas from goal or seed"],
            ["2","Adversarial","Stress-test against critics"],
            ["3","Stakes","Vote on attention · money · social · action"],
            ["4","Equilibrium","Iterate until stable"],
            ["5","Synthesis","Rank, distill insights, draft report"],
          ].map(([n,t,s]) => (
            <div key={n} className="card" style={{ padding: 14 }}>
              <div style={{ display: "flex", alignItems: "baseline", gap: 8 }}>
                <span className="tnum" style={{ fontFamily: "var(--font-mono)", fontSize: 11, color: "var(--ink-3)" }}>0{n}</span>
                <div style={{ fontWeight: 500, fontSize: 13 }}>{t}</div>
              </div>
              <div style={{ fontSize: 11, color: "var(--ink-2)", marginTop: 6, lineHeight: 1.45 }}>{s}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

window.Brief = Brief;

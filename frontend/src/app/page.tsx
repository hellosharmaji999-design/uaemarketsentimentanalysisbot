"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api, AgentSummary } from "@/lib/api";

const NATIONALITIES = [
  { id: "emirati", label: "Emirati" },
  { id: "western_expat", label: "Western expat" },
  { id: "arab_expat", label: "Arab expat" },
  { id: "south_asian_professional", label: "S. Asian professional" },
  { id: "south_asian_working_class", label: "S. Asian working-class" },
  { id: "filipino_se_asian", label: "Filipino / SE Asian" },
  { id: "other", label: "Other" },
];

const LANGUAGES = [
  "english",
  "arabic_khaleeji",
  "arabic_levantine_egyptian",
  "hindi_urdu",
  "malayalam",
  "tagalog",
];

const PRESETS = [
  {
    label: "Pet + Mercedes",
    text: "Share your pet on Instagram with #InsuredAndLoved to win a Mercedes.",
  },
  {
    label: "Cash credit",
    text: "Get 100 AED supermarket credit when you renew your home contents policy this month.",
  },
  {
    label: "Claim stories",
    text: "Read three real-customer claim stories from Sharjah families on our site, then chat with a broker on WhatsApp in Arabic or English.",
  },
];

export default function Home() {
  const router = useRouter();
  const [mode, setMode] = useState<"reaction" | "generate">("reaction");
  const [campaign, setCampaign] = useState(PRESETS[0].text);
  const [goal, setGoal] = useState(
    "Grow new motor-insurance customer acquisition among Filipino and South Asian working-class segments in Sharjah and the Northern Emirates over the next quarter.",
  );
  const [brand, setBrand] = useState(
    "Mid-tier UAE-based motor + home insurer. Brand voice: warm, slightly cheeky, family-first.",
  );
  const [segments, setSegments] = useState<string[]>([]);
  const [languages, setLanguages] = useState<string[]>([]);
  const [topN, setTopN] = useState(6);
  const [sample, setSample] = useState(80);
  const [rounds, setRounds] = useState(4);
  const [network, setNetwork] = useState(50);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [summary, setSummary] = useState<AgentSummary | null>(null);

  useEffect(() => {
    api.agentsSummary().then(setSummary).catch(() => {});
  }, []);

  const toggle = (list: string[], value: string, setter: (v: string[]) => void) => {
    setter(list.includes(value) ? list.filter((x) => x !== value) : [...list, value]);
  };

  async function submit() {
    setSubmitting(true);
    setError(null);
    try {
      const body =
        mode === "reaction"
          ? {
              mode,
              campaign_text: campaign,
              brand_context: brand || undefined,
              target_segments: segments.length ? segments : undefined,
              language_constraints: languages.length ? languages : undefined,
              sample_size: sample,
              rounds,
              network_size: network,
            }
          : {
              mode,
              goal_text: goal,
              brand_context: brand || undefined,
              target_segments: segments.length ? segments : undefined,
              language_constraints: languages.length ? languages : undefined,
              top_n: topN,
              sample_size: sample,
              rounds,
              network_size: network,
            };
      const res = await api.startFull(body);
      router.push(`/runs/${res.run_id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setSubmitting(false);
    }
  }

  const disabled =
    submitting ||
    (mode === "reaction" ? campaign.trim().length < 4 : goal.trim().length < 4);

  const populationLabel = summary
    ? `${summary.total.toLocaleString()} agents · ${
        Object.keys(summary.by_nationality).length
      } nationalities · ${Object.keys(summary.by_archetype).length} archetypes`
    : "loading population…";

  return (
    <div className="page narrow">
      <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", marginBottom: 4 }}>
        <div className="eyebrow">Compose</div>
        <span style={{ fontSize: 12, color: "var(--ink-2)", fontFamily: "var(--font-mono)" }}>
          {populationLabel}
        </span>
      </div>
      <h1 style={{ fontSize: 36, fontWeight: 600, letterSpacing: "-0.02em", marginTop: 8 }}>
        New brief
      </h1>
      <p style={{ fontSize: 15, color: "var(--ink-2)", marginTop: 8, maxWidth: 640 }}>
        Submit a campaign or a marketing goal. The engine runs all five pipeline stages —
        generate, adversarial, stakes, equilibrium, synthesis — against the synthetic UAE
        population and returns a ranked verdict with regional + segment evidence.
      </p>

      {/* Mode toggle */}
      <div
        style={{
          display: "flex",
          gap: 4,
          padding: 4,
          background: "var(--surface-2)",
          border: "1px solid var(--hairline)",
          borderRadius: "var(--r-3)",
          marginTop: 28,
          width: "fit-content",
        }}
      >
        {[
          { id: "reaction" as const, label: "Reaction", sub: "Judge a specific campaign" },
          { id: "generate" as const, label: "Generate", sub: "Ideas from a goal, ranked" },
        ].map((m) => (
          <button
            key={m.id}
            onClick={() => setMode(m.id)}
            className="btn"
            style={{
              background: mode === m.id ? "var(--surface)" : "transparent",
              border: "none",
              boxShadow: mode === m.id ? "var(--sh-1)" : "none",
              padding: "8px 16px",
              flexDirection: "column",
              alignItems: "flex-start",
              gap: 1,
            }}
          >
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
              <label className="fld-label">Campaign · what&apos;s being proposed</label>
              <textarea
                className="textarea"
                rows={3}
                value={campaign}
                onChange={(e) => setCampaign(e.target.value)}
              />
              <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginTop: 10 }}>
                <span
                  style={{
                    fontSize: 11,
                    color: "var(--ink-3)",
                    marginRight: 4,
                    alignSelf: "center",
                    textTransform: "uppercase",
                    letterSpacing: ".06em",
                  }}
                >
                  Preset
                </span>
                {PRESETS.map((p) => (
                  <button
                    key={p.label}
                    className="chip"
                    onClick={() => setCampaign(p.text)}
                  >
                    {p.label}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <>
              <div className="fld">
                <label className="fld-label">Marketing goal</label>
                <textarea
                  className="textarea"
                  rows={3}
                  value={goal}
                  onChange={(e) => setGoal(e.target.value)}
                />
              </div>
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 10,
                  marginTop: 12,
                  fontSize: 13,
                  color: "var(--ink-2)",
                }}
              >
                <span>Evaluate top</span>
                <input
                  className="input"
                  type="number"
                  min={2}
                  max={10}
                  value={topN}
                  onChange={(e) => setTopN(+e.target.value || 6)}
                  style={{ width: 56, padding: "5px 8px", textAlign: "center" }}
                />
                <span>ideas downstream from the generated pool</span>
              </div>
            </>
          )}
        </div>

        <div style={{ borderTop: "1px solid var(--hairline)" }} />

        <div style={{ padding: "16px 24px" }}>
          <div className="fld">
            <label className="fld-label">Brand context · voice, positioning, jurisdiction</label>
            <textarea
              className="textarea"
              rows={2}
              value={brand}
              onChange={(e) => setBrand(e.target.value)}
            />
          </div>
        </div>

        <div style={{ borderTop: "1px solid var(--hairline)" }} />

        {/* Targeting */}
        <div style={{ padding: "16px 24px" }}>
          <div className="fld-label" style={{ marginBottom: 10 }}>
            Target segments
          </div>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
            {NATIONALITIES.map((n) => (
              <button
                key={n.id}
                className={`chip ${segments.includes(n.id) ? "active" : ""}`}
                onClick={() => toggle(segments, n.id, setSegments)}
              >
                {n.label}
              </button>
            ))}
          </div>
          <div className="fld-label" style={{ marginTop: 18, marginBottom: 10 }}>
            Language constraints
          </div>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
            {LANGUAGES.map((l) => (
              <button
                key={l}
                className={`chip ${languages.includes(l) ? "active" : ""}`}
                onClick={() => toggle(languages, l, setLanguages)}
              >
                {l.replace(/_/g, " ")}
              </button>
            ))}
          </div>
        </div>

        <div style={{ borderTop: "1px solid var(--hairline)" }} />

        {/* Engine knobs */}
        <div
          style={{
            padding: "16px 24px",
            display: "grid",
            gridTemplateColumns: "repeat(3, 1fr)",
            gap: 16,
          }}
        >
          {[
            { label: "Sample size · n", v: sample, set: setSample, min: 20, max: 200, hint: "agents per stake vote" },
            { label: "Adversarial rounds", v: rounds, set: setRounds, min: 2, max: 6, hint: "until equilibrium" },
            { label: "Network size", v: network, set: setNetwork, min: 10, max: 80, hint: "social-graph fanout" },
          ].map((k) => (
            <div key={k.label}>
              <div
                style={{
                  fontSize: 11,
                  color: "var(--ink-2)",
                  textTransform: "uppercase",
                  letterSpacing: ".06em",
                  marginBottom: 6,
                }}
              >
                {k.label}
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <input
                  type="range"
                  min={k.min}
                  max={k.max}
                  value={k.v}
                  onChange={(e) => k.set(+e.target.value)}
                  style={{ flex: 1, accentColor: "var(--accent)" }}
                />
                <span
                  className="tnum"
                  style={{
                    fontFamily: "var(--font-mono)",
                    fontSize: 13,
                    minWidth: 28,
                    textAlign: "right",
                  }}
                >
                  {k.v}
                </span>
              </div>
              <div style={{ fontSize: 11, color: "var(--ink-3)", marginTop: 4 }}>{k.hint}</div>
            </div>
          ))}
        </div>

        {error && (
          <div
            style={{
              margin: "0 24px 12px",
              padding: 10,
              borderRadius: 6,
              background: "var(--neg-tint)",
              color: "var(--neg)",
              fontSize: 12,
            }}
          >
            {error}
          </div>
        )}

        <div style={{ borderTop: "1px solid var(--hairline)" }} />

        {/* Submit */}
        <div
          style={{
            padding: "16px 24px",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            background: "var(--surface-2)",
            borderBottomLeftRadius: "var(--r-4)",
            borderBottomRightRadius: "var(--r-4)",
          }}
        >
          <div style={{ fontSize: 12, color: "var(--ink-2)" }}>
            On submit · redirect to the run page with live progress
          </div>
          <button
            className="btn primary lg"
            onClick={submit}
            disabled={disabled}
          >
            {submitting ? "Starting…" : "Run pipeline"}
            <span className="kbd">⌘ ⏎</span>
          </button>
        </div>
      </div>

      {/* Pipeline preview */}
      <div style={{ marginTop: 28 }}>
        <div className="eyebrow" style={{ marginBottom: 10 }}>
          Pipeline · 5 stages
        </div>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(5, 1fr)", gap: 8 }}>
          {[
            ["1", "Generate", "Produce ideas from goal or seed"],
            ["2", "Adversarial", "Stress-test against critics"],
            ["3", "Stakes", "Vote on attention · money · social · action"],
            ["4", "Equilibrium", "Iterate until stable"],
            ["5", "Synthesis", "Rank, distill insights, draft report"],
          ].map(([n, t, s]) => (
            <div key={n} className="card" style={{ padding: 14 }}>
              <div style={{ display: "flex", alignItems: "baseline", gap: 8 }}>
                <span
                  className="tnum"
                  style={{ fontFamily: "var(--font-mono)", fontSize: 11, color: "var(--ink-3)" }}
                >
                  0{n}
                </span>
                <div style={{ fontWeight: 500, fontSize: 13 }}>{t}</div>
              </div>
              <div
                style={{
                  fontSize: 11,
                  color: "var(--ink-2)",
                  marginTop: 6,
                  lineHeight: 1.45,
                }}
              >
                {s}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

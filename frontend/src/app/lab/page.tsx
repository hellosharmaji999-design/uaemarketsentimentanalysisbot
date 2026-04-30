"use client";

import { useEffect, useState } from "react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

type AgentSummary = {
  total: number;
  by_nationality: Record<string, number>;
  by_archetype: Record<string, number>;
  by_emirate: Record<string, number>;
  by_income: Record<string, number>;
  by_primary_language: Record<string, number>;
  use_real_llm: boolean;
};

type CriticDetail = {
  agent_id: string;
  nationality: string;
  emirate: string;
  income_tier: string;
  archetype: string;
  primary_language: string;
  would_survive: boolean;
  objections: string[];
  cultural_flags: string[];
  cost_usd: number;
  mock: boolean;
};

type Stage2Response = {
  run_id: string;
  idea: string;
  survival_count: number;
  total_critics: number;
  objections: string[];
  cultural_flags: string[];
  flag_counts: Record<string, number>;
  duration_s: number;
  total_cost_usd: number;
  use_real_llm: boolean;
  details: CriticDetail[];
};

type RunListItem = {
  id: string;
  status: string;
  validation_status: string;
  created_at: string;
  completed_at: string | null;
  total_cost_usd: number;
  idea: string | null;
};

const PRESET_IDEAS = [
  "Share your pet photo with #InsuredAndLoved on Instagram to win a Mercedes.",
  "Get 100 AED credit when you post a 30-second TikTok review of our motor policy.",
  "We've reduced motor insurance prices by 5%.",
  "Free annual health check-up at any clinic when you renew with us.",
];

const DEFAULT_STAKE_IDEAS = [
  "Insurance Co. pays your first month's premium free when you switch your motor policy and we'll send the renewal reminder in your preferred language.",
  "Share your pet on Instagram with #InsuredAndLoved to win a Mercedes.",
  "Read three real-customer claim stories from Sharjah families on our site, then chat with a broker on WhatsApp in Arabic or English.",
  "Get 100 AED supermarket credit when you renew your home contents policy this month.",
  "Insurance Co. has a brand new logo and updated website.",
];

const STAKE_TYPES = ["attention", "money", "social", "action"] as const;
type StakeType = (typeof STAKE_TYPES)[number];

type FullResponse = {
  run_id: string;
  mode: string;
  duration_s: number;
  total_cost_usd: number;
  use_real_llm: boolean;
  ideas: { id: string; text: string }[];
  generated_pool: { id: string; text: string; angle?: string; rationale?: string }[];
  ranked_ideas: {
    idea_id: string;
    rank: number;
    score: number;
    headline: string;
    text: string;
    strengths: string[];
    risks: string[];
  }[];
  segment_heatmap: Record<string, Record<string, Record<string, number>>>;
  key_insights: string[];
  confidence: string;
  watch_outs: string[];
  markdown_report: string;
  markdown_path: string;
  stage_costs: Record<string, number>;
};

type Stage4Summary = {
  round: number;
  mean_sentiment: number;
  std_sentiment: number;
  mean_action_likelihood: number;
  min_sentiment: number;
  max_sentiment: number;
  by_nationality_mean_sentiment: Record<string, number>;
  by_archetype_mean_sentiment: Record<string, number>;
};

type Stage4Detail = {
  idea: { id: string; text: string };
  network: {
    nodes: number;
    edges: number;
    mean_degree: number;
    max_degree: number;
    components: number;
  };
  summaries: Stage4Summary[];
  amplifiers: number;
  killers: number;
  flips_to_positive: number;
  flips_to_negative: number;
  nationality_delta_mean: Record<string, number>;
  archetype_delta_mean: Record<string, number>;
  verdict: string;
};

type Stage4Response = {
  run_id: string;
  duration_s: number;
  total_cost_usd: number;
  use_real_llm: boolean;
  rounds: number;
  network_size: number;
  details: Stage4Detail[];
};

type Stage3Response = {
  run_id: string;
  n_sampled: number;
  n_money_voters: number;
  n_social_voters: number;
  duration_s: number;
  total_cost_usd: number;
  use_real_llm: boolean;
  ideas: { id: string; text: string }[];
  rankings: Record<string, Record<StakeType, number>>;
  by_nationality: Record<string, Record<StakeType, Record<string, number>>>;
  by_archetype: Record<string, Record<StakeType, Record<string, number>>>;
  by_income: Record<string, Record<StakeType, Record<string, number>>>;
};

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-lg border border-zinc-200 bg-white px-4 py-3">
      <div className="text-xs uppercase tracking-wide text-zinc-500">{label}</div>
      <div className="mt-1 text-xl font-semibold text-zinc-900">{value}</div>
    </div>
  );
}

function DistTable({ title, data }: { title: string; data: Record<string, number> }) {
  const entries = Object.entries(data).sort((a, b) => b[1] - a[1]);
  const max = Math.max(...entries.map((e) => e[1]), 1);
  return (
    <div className="rounded-lg border border-zinc-200 bg-white p-4">
      <h3 className="mb-3 text-sm font-semibold uppercase tracking-wide text-zinc-700">
        {title}
      </h3>
      <ul className="space-y-1.5">
        {entries.map(([k, v]) => (
          <li key={k} className="flex items-center gap-2 text-sm">
            <span className="w-44 shrink-0 truncate text-zinc-700">{k}</span>
            <div className="relative h-2 flex-1 overflow-hidden rounded-full bg-zinc-100">
              <div
                className="absolute inset-y-0 left-0 rounded-full bg-emerald-500"
                style={{ width: `${(v / max) * 100}%` }}
              />
            </div>
            <span className="w-8 shrink-0 text-right tabular-nums text-zinc-600">{v}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function Home() {
  const [summary, setSummary] = useState<AgentSummary | null>(null);
  const [summaryError, setSummaryError] = useState<string | null>(null);
  const [idea, setIdea] = useState(PRESET_IDEAS[0]);
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);
  const [result, setResult] = useState<Stage2Response | null>(null);
  const [recent, setRecent] = useState<RunListItem[]>([]);

  const [stakeIdeas, setStakeIdeas] = useState<string[]>(DEFAULT_STAKE_IDEAS);
  const [stakeSampleSize, setStakeSampleSize] = useState(100);
  const [stakeRunning, setStakeRunning] = useState(false);
  const [stakeError, setStakeError] = useState<string | null>(null);
  const [stakeResult, setStakeResult] = useState<Stage3Response | null>(null);
  const [stakeSegmentView, setStakeSegmentView] = useState<
    "by_nationality" | "by_archetype" | "by_income"
  >("by_nationality");
  const [stakeStakeView, setStakeStakeView] = useState<StakeType>("attention");

  const [eqIdeas, setEqIdeas] = useState<string[]>(DEFAULT_STAKE_IDEAS.slice(0, 3));
  const [eqRounds, setEqRounds] = useState(4);
  const [eqNetSize, setEqNetSize] = useState(50);
  const [eqRunning, setEqRunning] = useState(false);
  const [eqError, setEqError] = useState<string | null>(null);
  const [eqResult, setEqResult] = useState<Stage4Response | null>(null);

  const [fullMode, setFullMode] = useState<"reaction" | "generate">("reaction");
  const [fullGoal, setFullGoal] = useState(
    "Grow new motor-insurance customer acquisition among Filipino and South Asian working-class segments in Sharjah and the Northern Emirates over the next quarter.",
  );
  const [fullTopN, setFullTopN] = useState(6);
  const [fullCampaign, setFullCampaign] = useState(
    "Share your pet on Instagram with #InsuredAndLoved to win a Mercedes.",
  );
  const [fullAlternatives, setFullAlternatives] = useState<string[]>([
    "Insurance Co. pays your first month's premium free when you switch your motor policy and we'll send the renewal reminder in your preferred language.",
    "Get 100 AED supermarket credit when you renew your home contents policy this month.",
    "Read three real-customer claim stories from Sharjah families on our site, then chat with a broker on WhatsApp in Arabic or English.",
  ]);
  const [fullSampleSize, setFullSampleSize] = useState(80);
  const [fullRounds, setFullRounds] = useState(4);
  const [fullNetSize, setFullNetSize] = useState(50);
  const [fullRunning, setFullRunning] = useState(false);
  const [fullError, setFullError] = useState<string | null>(null);
  const [fullResult, setFullResult] = useState<FullResponse | null>(null);
  const [showRawMarkdown, setShowRawMarkdown] = useState(false);
  const [fullProgress, setFullProgress] = useState<string[]>([]);
  const [fullStageCosts, setFullStageCosts] = useState<Record<string, number>>({});

  async function loadSummary() {
    try {
      const r = await fetch(`${API}/api/agents/summary`);
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      setSummary(await r.json());
      setSummaryError(null);
    } catch (e) {
      setSummaryError(e instanceof Error ? e.message : String(e));
    }
  }

  async function loadRecent() {
    try {
      const r = await fetch(`${API}/api/runs?limit=10`);
      if (!r.ok) return;
      setRecent(await r.json());
    } catch {
      /* non-fatal */
    }
  }

  useEffect(() => {
    /* eslint-disable react-hooks/set-state-in-effect */
    loadSummary();
    loadRecent();
    /* eslint-enable react-hooks/set-state-in-effect */
  }, []);

  async function runFull() {
    setFullRunning(true);
    setFullError(null);
    setFullResult(null);
    setFullProgress([]);
    setFullStageCosts({});
    try {
      const body =
        fullMode === "reaction"
          ? {
              mode: "reaction" as const,
              campaign_text: fullCampaign,
              alternatives: fullAlternatives.filter((a) => a.trim().length >= 4),
              sample_size: fullSampleSize,
              rounds: fullRounds,
              network_size: fullNetSize,
            }
          : {
              mode: "generate" as const,
              goal_text: fullGoal,
              top_n: fullTopN,
              sample_size: fullSampleSize,
              rounds: fullRounds,
              network_size: fullNetSize,
            };
      const r = await fetch(`${API}/api/runs/full`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!r.ok) {
        const text = await r.text();
        throw new Error(`HTTP ${r.status}: ${text}`);
      }
      const { run_id }: { run_id: string } = await r.json();
      setFullProgress([`run started · ${run_id.slice(0, 8)}`]);

      await new Promise<void>((resolve, reject) => {
        const es = new EventSource(`${API}/api/runs/${run_id}/stream`);

        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const handle = (label: string, payload: any) => {
          setFullProgress((prev) => [...prev, label]);
          if (payload && typeof payload.cost_usd === "number") {
            setFullStageCosts((prev) => ({
              ...prev,
              [payload.idea_id ? `${label} ${payload.idea_id}` : label]:
                (prev[label] ?? 0) + payload.cost_usd,
            }));
          }
        };

        es.addEventListener("pipeline_started", (ev) => {
          const data = JSON.parse((ev as MessageEvent).data);
          handle("pipeline started", data.payload);
        });
        es.addEventListener("stage_complete", (ev) => {
          const data = JSON.parse((ev as MessageEvent).data);
          const stage = data.stage as string;
          const p = data.payload || {};
          let label = `${stage} done`;
          if (p.idea_id) label += ` (${p.idea_id})`;
          if (typeof p.cost_usd === "number") label += ` · $${p.cost_usd.toFixed(4)}`;
          handle(label, p);
          // Stage 5 complete carries the full report payload — render it.
          if (stage === "stage5_synthesis") {
            const result: FullResponse = {
              run_id,
              mode: p.mode,
              duration_s: p.duration_s,
              total_cost_usd: p.total_cost_usd,
              use_real_llm: false,
              ideas: p.ideas || [],
              generated_pool: p.generated_pool || [],
              ranked_ideas: p.ranked_ideas || [],
              segment_heatmap: p.segment_heatmap || {},
              key_insights: p.key_insights || [],
              confidence: p.confidence || "",
              watch_outs: p.watch_outs || [],
              markdown_report: p.markdown_report || "",
              markdown_path: p.markdown_path || "",
              stage_costs: p.stage_costs || {},
            };
            setFullResult(result);
          }
        });
        es.addEventListener("pipeline_complete", () => {
          setFullProgress((prev) => [...prev, "pipeline complete"]);
          es.close();
          loadRecent();
          resolve();
        });
        es.addEventListener("pipeline_failed", (ev) => {
          const data = JSON.parse((ev as MessageEvent).data);
          es.close();
          reject(new Error(data.payload?.error || "pipeline failed"));
        });
        es.onerror = () => {
          es.close();
          reject(new Error("SSE connection failed"));
        };
      });
    } catch (e) {
      setFullError(e instanceof Error ? e.message : String(e));
    } finally {
      setFullRunning(false);
    }
  }

  async function runStage4() {
    setEqRunning(true);
    setEqError(null);
    setEqResult(null);
    try {
      const r = await fetch(`${API}/api/runs/stage4`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ideas: eqIdeas
            .map((t, i) => ({ id: `idea_${String.fromCharCode(97 + i)}`, text: t.trim() }))
            .filter((x) => x.text.length >= 4),
          rounds: eqRounds,
          network_size: eqNetSize,
        }),
      });
      if (!r.ok) {
        const text = await r.text();
        throw new Error(`HTTP ${r.status}: ${text}`);
      }
      const data: Stage4Response = await r.json();
      setEqResult(data);
      loadRecent();
    } catch (e) {
      setEqError(e instanceof Error ? e.message : String(e));
    } finally {
      setEqRunning(false);
    }
  }

  async function runStage3() {
    setStakeRunning(true);
    setStakeError(null);
    setStakeResult(null);
    try {
      const r = await fetch(`${API}/api/runs/stage3`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ideas: stakeIdeas
            .map((t, i) => ({ id: `idea_${String.fromCharCode(97 + i)}`, text: t.trim() }))
            .filter((x) => x.text.length >= 4),
          sample_size: stakeSampleSize,
        }),
      });
      if (!r.ok) {
        const text = await r.text();
        throw new Error(`HTTP ${r.status}: ${text}`);
      }
      const data: Stage3Response = await r.json();
      setStakeResult(data);
      loadRecent();
    } catch (e) {
      setStakeError(e instanceof Error ? e.message : String(e));
    } finally {
      setStakeRunning(false);
    }
  }

  async function runStage2() {
    setRunning(true);
    setRunError(null);
    setResult(null);
    try {
      const r = await fetch(`${API}/api/runs/stage2`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ idea }),
      });
      if (!r.ok) {
        const text = await r.text();
        throw new Error(`HTTP ${r.status}: ${text}`);
      }
      const data: Stage2Response = await r.json();
      setResult(data);
      loadRecent();
    } catch (e) {
      setRunError(e instanceof Error ? e.message : String(e));
    } finally {
      setRunning(false);
    }
  }

  return (
    <main className="min-h-screen bg-zinc-50 text-zinc-900">
      <header className="border-b border-zinc-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
          <div>
            <h1 className="text-xl font-semibold">UAE Insurance Marketing Simulator</h1>
            <p className="text-sm text-zinc-500">
              Synthetic-population engine — Stage 2 (Adversarial gauntlet) MVP
            </p>
          </div>
          <div className="flex items-center gap-2 text-xs">
            <span
              className={`rounded-full px-2.5 py-1 font-medium ${
                summary?.use_real_llm
                  ? "bg-amber-100 text-amber-800"
                  : "bg-emerald-100 text-emerald-800"
              }`}
            >
              {summary?.use_real_llm ? "REAL LLM" : "MOCK LLM (zero cost)"}
            </span>
          </div>
        </div>
      </header>

      <div className="mx-auto max-w-6xl space-y-8 px-6 py-8">
        {/* Population panel */}
        <section>
          <h2 className="mb-3 text-lg font-semibold">Synthetic population</h2>
          {summaryError && (
            <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800">
              Could not reach backend at <code>{API}</code>: {summaryError}
              <div className="mt-1 text-xs">
                Start it with:{" "}
                <code>uv run uvicorn uae_sim.api:app --reload --port 8000</code>
              </div>
            </div>
          )}
          {summary && (
            <>
              <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
                <Stat label="Agents" value={summary.total} />
                <Stat label="Nationalities" value={Object.keys(summary.by_nationality).length} />
                <Stat label="Archetypes" value={Object.keys(summary.by_archetype).length} />
                <Stat label="Languages" value={Object.keys(summary.by_primary_language).length} />
              </div>
              <div className="grid grid-cols-1 gap-3 lg:grid-cols-3">
                <DistTable title="By nationality" data={summary.by_nationality} />
                <DistTable title="By archetype" data={summary.by_archetype} />
                <DistTable title="By emirate" data={summary.by_emirate} />
                <DistTable title="By income tier" data={summary.by_income} />
                <DistTable title="By primary language" data={summary.by_primary_language} />
              </div>
            </>
          )}
        </section>

        {/* Run panel */}
        <section>
          <h2 className="mb-3 text-lg font-semibold">Run adversarial gauntlet</h2>
          <div className="rounded-lg border border-zinc-200 bg-white p-5">
            <label className="text-sm font-medium text-zinc-700">Campaign idea</label>
            <textarea
              value={idea}
              onChange={(e) => setIdea(e.target.value)}
              rows={3}
              className="mt-2 w-full rounded-md border border-zinc-300 p-3 text-sm shadow-sm focus:border-zinc-900 focus:outline-none"
            />
            <div className="mt-2 flex flex-wrap gap-2">
              {PRESET_IDEAS.map((p) => (
                <button
                  key={p}
                  onClick={() => setIdea(p)}
                  className="rounded-full border border-zinc-200 bg-zinc-50 px-3 py-1 text-xs text-zinc-700 hover:bg-zinc-100"
                >
                  {p.length > 60 ? p.slice(0, 60) + "…" : p}
                </button>
              ))}
            </div>
            <div className="mt-4 flex items-center gap-3">
              <button
                onClick={runStage2}
                disabled={running || !idea.trim()}
                className="rounded-md bg-zinc-900 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-zinc-800 disabled:cursor-not-allowed disabled:bg-zinc-400"
              >
                {running ? "Running 10 critics…" : "Run Stage 2"}
              </button>
              {result && (
                <span className="text-xs text-zinc-500">
                  Last run: {result.duration_s.toFixed(2)}s · ${result.total_cost_usd.toFixed(4)}
                </span>
              )}
            </div>
            {runError && (
              <div className="mt-3 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
                {runError}
              </div>
            )}
          </div>
        </section>

        {/* Result panel */}
        {result && (
          <section>
            <h2 className="mb-3 text-lg font-semibold">Result</h2>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
              <Stat
                label="Survival"
                value={`${result.survival_count} / ${result.total_critics}`}
              />
              <Stat label="Critics" value={result.total_critics} />
              <Stat
                label="Cultural flags"
                value={Object.keys(result.flag_counts).length}
              />
              <Stat label="Cost (USD)" value={`$${result.total_cost_usd.toFixed(4)}`} />
            </div>

            {Object.keys(result.flag_counts).length > 0 && (
              <div className="mt-4 rounded-lg border border-zinc-200 bg-white p-4">
                <h3 className="mb-3 text-sm font-semibold uppercase tracking-wide text-zinc-700">
                  Cultural flags raised
                </h3>
                <div className="flex flex-wrap gap-2">
                  {Object.entries(result.flag_counts)
                    .sort((a, b) => b[1] - a[1])
                    .map(([flag, n]) => (
                      <span
                        key={flag}
                        className="rounded-full bg-amber-50 px-3 py-1 text-xs font-medium text-amber-900 ring-1 ring-amber-200"
                      >
                        {flag} <span className="text-amber-700">×{n}</span>
                      </span>
                    ))}
                </div>
              </div>
            )}

            <div className="mt-4 rounded-lg border border-zinc-200 bg-white">
              <h3 className="border-b border-zinc-100 px-4 py-3 text-sm font-semibold uppercase tracking-wide text-zinc-700">
                Per-critic verdicts
              </h3>
              <ul className="divide-y divide-zinc-100">
                {result.details.map((d) => (
                  <li key={d.agent_id} className="px-4 py-3">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2 text-xs text-zinc-600">
                        <span className="font-mono text-zinc-400">
                          {d.agent_id.slice(0, 8)}
                        </span>
                        <span className="rounded bg-zinc-100 px-1.5 py-0.5">
                          {d.nationality}
                        </span>
                        <span className="rounded bg-zinc-100 px-1.5 py-0.5">{d.emirate}</span>
                        <span className="rounded bg-zinc-100 px-1.5 py-0.5">
                          {d.income_tier}
                        </span>
                        <span className="rounded bg-zinc-100 px-1.5 py-0.5">{d.archetype}</span>
                        <span className="rounded bg-zinc-100 px-1.5 py-0.5">
                          {d.primary_language}
                        </span>
                      </div>
                      <span
                        className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                          d.would_survive
                            ? "bg-emerald-50 text-emerald-800 ring-1 ring-emerald-200"
                            : "bg-red-50 text-red-800 ring-1 ring-red-200"
                        }`}
                      >
                        {d.would_survive ? "would survive" : "would NOT survive"}
                      </span>
                    </div>
                    <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-zinc-800">
                      {d.objections.map((o, i) => (
                        <li key={i}>{o}</li>
                      ))}
                    </ul>
                    {d.cultural_flags.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1">
                        {d.cultural_flags.map((f) => (
                          <span
                            key={f}
                            className="rounded bg-amber-50 px-1.5 py-0.5 text-xs text-amber-900 ring-1 ring-amber-200"
                          >
                            {f}
                          </span>
                        ))}
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          </section>
        )}

        {/* Stage 3 — Stakes */}
        <section>
          <h2 className="mb-3 text-lg font-semibold">
            Stakes test (Stage 3) — forced preference revelation
          </h2>
          <div className="rounded-lg border border-zinc-200 bg-white p-5">
            <p className="mb-3 text-sm text-zinc-600">
              Each sampled agent sees the full list and is forced to pick: ONE that catches the
              eye, ONE worth 50 AED of attention, TWO they&apos;d share with a friend, ONE
              they&apos;d click right now.
            </p>
            <div className="space-y-2">
              {stakeIdeas.map((idea, i) => (
                <div key={i} className="flex items-start gap-2">
                  <span className="mt-2 w-16 shrink-0 font-mono text-xs text-zinc-500">
                    idea_{String.fromCharCode(97 + i)}
                  </span>
                  <textarea
                    value={idea}
                    rows={2}
                    onChange={(e) => {
                      const next = [...stakeIdeas];
                      next[i] = e.target.value;
                      setStakeIdeas(next);
                    }}
                    className="w-full rounded-md border border-zinc-300 p-2 text-sm shadow-sm focus:border-zinc-900 focus:outline-none"
                  />
                  <button
                    onClick={() => setStakeIdeas(stakeIdeas.filter((_, j) => j !== i))}
                    disabled={stakeIdeas.length <= 1}
                    className="mt-1 rounded px-2 py-1 text-xs text-zinc-500 hover:text-red-600 disabled:opacity-40"
                  >
                    remove
                  </button>
                </div>
              ))}
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-3">
              <button
                onClick={() => stakeIdeas.length < 7 && setStakeIdeas([...stakeIdeas, ""])}
                disabled={stakeIdeas.length >= 7}
                className="rounded border border-zinc-300 px-3 py-1 text-xs text-zinc-700 hover:bg-zinc-50 disabled:opacity-40"
              >
                + add idea ({stakeIdeas.length}/7)
              </button>
              <button
                onClick={() => setStakeIdeas(DEFAULT_STAKE_IDEAS)}
                className="rounded border border-zinc-300 px-3 py-1 text-xs text-zinc-700 hover:bg-zinc-50"
              >
                reset to defaults
              </button>
              <label className="ml-auto text-xs text-zinc-600">
                sample size:{" "}
                <input
                  type="number"
                  min={10}
                  max={200}
                  value={stakeSampleSize}
                  onChange={(e) => setStakeSampleSize(Number(e.target.value) || 100)}
                  className="ml-1 w-20 rounded border border-zinc-300 px-2 py-1 text-xs"
                />
              </label>
              <button
                onClick={runStage3}
                disabled={stakeRunning || stakeIdeas.every((i) => i.trim().length < 4)}
                className="rounded-md bg-zinc-900 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-zinc-800 disabled:cursor-not-allowed disabled:bg-zinc-400"
              >
                {stakeRunning ? `Running ${stakeSampleSize} agents…` : "Run Stage 3"}
              </button>
            </div>
            {stakeError && (
              <div className="mt-3 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
                {stakeError}
              </div>
            )}
          </div>

          {stakeResult && (
            <div className="mt-4 space-y-4">
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <Stat label="Sampled" value={stakeResult.n_sampled} />
                <Stat
                  label="Money voters"
                  value={`${stakeResult.n_money_voters} / ${stakeResult.n_sampled}`}
                />
                <Stat label="Duration" value={`${stakeResult.duration_s.toFixed(2)}s`} />
                <Stat
                  label="Cost (USD)"
                  value={`$${stakeResult.total_cost_usd.toFixed(4)}`}
                />
              </div>

              {/* Overall ranking matrix */}
              <div className="overflow-hidden rounded-lg border border-zinc-200 bg-white">
                <h3 className="border-b border-zinc-100 px-4 py-3 text-sm font-semibold uppercase tracking-wide text-zinc-700">
                  Overall share-of-pick
                </h3>
                <table className="w-full text-sm">
                  <thead className="bg-zinc-50 text-xs uppercase tracking-wide text-zinc-500">
                    <tr>
                      <th className="px-4 py-2 text-left">Idea</th>
                      <th className="px-4 py-2 text-left">Text</th>
                      {STAKE_TYPES.map((s) => (
                        <th key={s} className="px-4 py-2 text-right">
                          {s}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-100">
                    {stakeResult.ideas.map((idea) => {
                      const r = stakeResult.rankings[idea.id] ?? {};
                      return (
                        <tr key={idea.id}>
                          <td className="px-4 py-2 font-mono text-xs text-zinc-500">
                            {idea.id}
                          </td>
                          <td className="px-4 py-2 max-w-md text-zinc-800">
                            <span className="line-clamp-2">{idea.text}</span>
                          </td>
                          {STAKE_TYPES.map((s) => {
                            const v = (r as Record<StakeType, number>)[s] ?? 0;
                            const pct = Math.round(v * 100);
                            return (
                              <td
                                key={s}
                                className="px-4 py-2 text-right tabular-nums text-zinc-800"
                              >
                                <div className="flex items-center justify-end gap-2">
                                  <div className="relative h-1.5 w-20 overflow-hidden rounded-full bg-zinc-100">
                                    <div
                                      className="absolute inset-y-0 left-0 rounded-full bg-emerald-500"
                                      style={{ width: `${pct}%` }}
                                    />
                                  </div>
                                  <span className="w-12 text-right text-xs">
                                    {v.toFixed(2)}
                                  </span>
                                </div>
                              </td>
                            );
                          })}
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              {/* Segment heatmap */}
              <div className="rounded-lg border border-zinc-200 bg-white p-4">
                <div className="mb-3 flex flex-wrap items-center gap-3">
                  <h3 className="text-sm font-semibold uppercase tracking-wide text-zinc-700">
                    Per-segment heatmap
                  </h3>
                  <div className="ml-auto flex gap-1 text-xs">
                    {(
                      [
                        ["by_nationality", "nationality"],
                        ["by_archetype", "archetype"],
                        ["by_income", "income"],
                      ] as const
                    ).map(([key, label]) => (
                      <button
                        key={key}
                        onClick={() => setStakeSegmentView(key)}
                        className={`rounded px-2 py-1 ${
                          stakeSegmentView === key
                            ? "bg-zinc-900 text-white"
                            : "bg-zinc-100 text-zinc-700 hover:bg-zinc-200"
                        }`}
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                  <div className="flex gap-1 text-xs">
                    {STAKE_TYPES.map((s) => (
                      <button
                        key={s}
                        onClick={() => setStakeStakeView(s)}
                        className={`rounded px-2 py-1 ${
                          stakeStakeView === s
                            ? "bg-emerald-600 text-white"
                            : "bg-emerald-50 text-emerald-800 hover:bg-emerald-100"
                        }`}
                      >
                        {s}
                      </button>
                    ))}
                  </div>
                </div>
                <table className="w-full text-xs">
                  <thead className="bg-zinc-50 text-zinc-500">
                    <tr>
                      <th className="px-2 py-1 text-left">segment</th>
                      {stakeResult.ideas.map((idea) => (
                        <th key={idea.id} className="px-2 py-1 text-right">
                          {idea.id}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(stakeResult[stakeSegmentView])
                      .sort(([a], [b]) => a.localeCompare(b))
                      .map(([seg, stakeMap]) => {
                        const row = stakeMap[stakeStakeView] ?? {};
                        return (
                          <tr key={seg} className="border-t border-zinc-100">
                            <td className="px-2 py-1 font-medium text-zinc-700">{seg}</td>
                            {stakeResult.ideas.map((idea) => {
                              const v = row[idea.id] ?? 0;
                              const pct = Math.round(v * 100);
                              const intensity = Math.min(95, 30 + pct * 0.7);
                              return (
                                <td
                                  key={idea.id}
                                  className="px-2 py-1 text-right tabular-nums"
                                  style={{
                                    backgroundColor:
                                      v > 0
                                        ? `hsl(150 ${intensity}% ${100 - pct * 0.4}%)`
                                        : undefined,
                                    color: v > 0.4 ? "white" : "rgb(63 63 70)",
                                  }}
                                >
                                  {v > 0 ? v.toFixed(2) : "·"}
                                </td>
                              );
                            })}
                          </tr>
                        );
                      })}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </section>

        {/* Stage 4 — Equilibrium */}
        <section>
          <h2 className="mb-3 text-lg font-semibold">
            Equilibrium simulation (Stage 4) — does it survive social contact?
          </h2>
          <div className="rounded-lg border border-zinc-200 bg-white p-5">
            <p className="mb-3 text-sm text-zinc-600">
              Each idea is dropped into a synthetic{" "}
              <span className="font-medium">{eqNetSize}-agent</span> social network and run for{" "}
              <span className="font-medium">{eqRounds}</span> rounds. Every round, agents see how
              their immediate neighbours felt last round and update.
            </p>
            <div className="space-y-2">
              {eqIdeas.map((idea, i) => (
                <div key={i} className="flex items-start gap-2">
                  <span className="mt-2 w-16 shrink-0 font-mono text-xs text-zinc-500">
                    idea_{String.fromCharCode(97 + i)}
                  </span>
                  <textarea
                    value={idea}
                    rows={2}
                    onChange={(e) => {
                      const next = [...eqIdeas];
                      next[i] = e.target.value;
                      setEqIdeas(next);
                    }}
                    className="w-full rounded-md border border-zinc-300 p-2 text-sm shadow-sm focus:border-zinc-900 focus:outline-none"
                  />
                  <button
                    onClick={() => setEqIdeas(eqIdeas.filter((_, j) => j !== i))}
                    disabled={eqIdeas.length <= 1}
                    className="mt-1 rounded px-2 py-1 text-xs text-zinc-500 hover:text-red-600 disabled:opacity-40"
                  >
                    remove
                  </button>
                </div>
              ))}
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-3">
              <button
                onClick={() => eqIdeas.length < 5 && setEqIdeas([...eqIdeas, ""])}
                disabled={eqIdeas.length >= 5}
                className="rounded border border-zinc-300 px-3 py-1 text-xs text-zinc-700 hover:bg-zinc-50 disabled:opacity-40"
              >
                + add idea ({eqIdeas.length}/5)
              </button>
              <button
                onClick={() => setEqIdeas(DEFAULT_STAKE_IDEAS.slice(0, 3))}
                className="rounded border border-zinc-300 px-3 py-1 text-xs text-zinc-700 hover:bg-zinc-50"
              >
                reset to top-3 defaults
              </button>
              <label className="ml-auto text-xs text-zinc-600">
                rounds:{" "}
                <input
                  type="number"
                  min={2}
                  max={6}
                  value={eqRounds}
                  onChange={(e) => setEqRounds(Number(e.target.value) || 4)}
                  className="ml-1 w-16 rounded border border-zinc-300 px-2 py-1 text-xs"
                />
              </label>
              <label className="text-xs text-zinc-600">
                network:{" "}
                <input
                  type="number"
                  min={10}
                  max={80}
                  value={eqNetSize}
                  onChange={(e) => setEqNetSize(Number(e.target.value) || 50)}
                  className="ml-1 w-16 rounded border border-zinc-300 px-2 py-1 text-xs"
                />
              </label>
              <button
                onClick={runStage4}
                disabled={eqRunning || eqIdeas.every((i) => i.trim().length < 4)}
                className="rounded-md bg-zinc-900 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-zinc-800 disabled:cursor-not-allowed disabled:bg-zinc-400"
              >
                {eqRunning
                  ? `Running ${eqIdeas.length} ideas × ${eqNetSize} agents × ${eqRounds} rounds…`
                  : "Run Stage 4"}
              </button>
            </div>
            {eqError && (
              <div className="mt-3 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
                {eqError}
              </div>
            )}
          </div>

          {eqResult && (
            <div className="mt-4 space-y-4">
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <Stat label="Ideas" value={eqResult.details.length} />
                <Stat label="Rounds" value={eqResult.rounds} />
                <Stat label="Duration" value={`${eqResult.duration_s.toFixed(2)}s`} />
                <Stat
                  label="Cost (USD)"
                  value={`$${eqResult.total_cost_usd.toFixed(4)}`}
                />
              </div>

              {eqResult.details.map((d) => {
                const maxAbsSenti = Math.max(
                  0.5,
                  ...d.summaries.map((s) =>
                    Math.max(Math.abs(s.min_sentiment), Math.abs(s.max_sentiment)),
                  ),
                );
                const verdictColor = d.verdict.includes("polaris")
                  ? "bg-amber-100 text-amber-900 ring-amber-300"
                  : d.verdict.includes("fades") || d.verdict.includes("flat")
                  ? "bg-zinc-100 text-zinc-700 ring-zinc-300"
                  : d.verdict.includes("stable") || d.verdict.includes("acceptance")
                  ? "bg-emerald-100 text-emerald-900 ring-emerald-300"
                  : "bg-sky-100 text-sky-900 ring-sky-300";
                return (
                  <div
                    key={d.idea.id}
                    className="rounded-lg border border-zinc-200 bg-white p-4"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="min-w-0">
                        <div className="font-mono text-xs text-zinc-500">{d.idea.id}</div>
                        <div className="text-sm text-zinc-800">{d.idea.text}</div>
                        <div className="mt-1 text-xs text-zinc-500">
                          network: {d.network.nodes} nodes · {d.network.edges} edges · mean deg{" "}
                          {d.network.mean_degree} · {d.network.components} component
                          {d.network.components === 1 ? "" : "s"}
                        </div>
                      </div>
                      <span
                        className={`rounded-full px-3 py-1 text-xs font-medium ring-1 ${verdictColor}`}
                      >
                        {d.verdict}
                      </span>
                    </div>

                    {/* Trajectory bars per round */}
                    <div className="mt-3 grid gap-2">
                      <div className="grid grid-cols-[3rem_1fr_5rem_5rem] items-center gap-2 text-xs uppercase tracking-wide text-zinc-500">
                        <span>round</span>
                        <span>sentiment range (min · mean · max)</span>
                        <span className="text-right">std</span>
                        <span className="text-right">action</span>
                      </div>
                      {d.summaries.map((s) => {
                        const minPct = ((s.min_sentiment + maxAbsSenti) / (2 * maxAbsSenti)) * 100;
                        const maxPct = ((s.max_sentiment + maxAbsSenti) / (2 * maxAbsSenti)) * 100;
                        const meanPct = ((s.mean_sentiment + maxAbsSenti) / (2 * maxAbsSenti)) * 100;
                        return (
                          <div
                            key={s.round}
                            className="grid grid-cols-[3rem_1fr_5rem_5rem] items-center gap-2 text-xs"
                          >
                            <span className="font-mono text-zinc-500">r{s.round}</span>
                            <div className="relative h-4 rounded bg-zinc-100">
                              <div className="absolute inset-y-0 left-1/2 w-px bg-zinc-300" />
                              <div
                                className="absolute inset-y-1 rounded bg-emerald-200"
                                style={{
                                  left: `${minPct}%`,
                                  width: `${Math.max(0, maxPct - minPct)}%`,
                                }}
                              />
                              <div
                                className="absolute top-0 bottom-0 w-1 rounded bg-emerald-700"
                                style={{ left: `calc(${meanPct}% - 2px)` }}
                                title={`mean ${s.mean_sentiment.toFixed(2)}`}
                              />
                              <span className="absolute inset-0 flex items-center justify-between px-1 font-mono text-[10px] text-zinc-700">
                                <span>{s.min_sentiment.toFixed(2)}</span>
                                <span className="font-semibold">{s.mean_sentiment.toFixed(2)}</span>
                                <span>{s.max_sentiment.toFixed(2)}</span>
                              </span>
                            </div>
                            <span className="text-right tabular-nums text-zinc-600">
                              {s.std_sentiment.toFixed(2)}
                            </span>
                            <span className="text-right tabular-nums text-zinc-600">
                              {s.mean_action_likelihood.toFixed(2)}
                            </span>
                          </div>
                        );
                      })}
                    </div>

                    {/* Amplifiers / killers + nationality drift */}
                    <div className="mt-4 grid gap-3 sm:grid-cols-2">
                      <div>
                        <div className="mb-1 text-xs uppercase tracking-wide text-zinc-500">
                          influence
                        </div>
                        <div className="flex flex-wrap gap-2 text-xs">
                          <span className="rounded bg-emerald-50 px-2 py-1 text-emerald-800 ring-1 ring-emerald-200">
                            amplifiers {d.amplifiers}
                          </span>
                          <span className="rounded bg-red-50 px-2 py-1 text-red-800 ring-1 ring-red-200">
                            killers {d.killers}
                          </span>
                          <span className="rounded bg-emerald-50 px-2 py-1 text-emerald-800 ring-1 ring-emerald-200">
                            flips → +{d.flips_to_positive}
                          </span>
                          <span className="rounded bg-red-50 px-2 py-1 text-red-800 ring-1 ring-red-200">
                            flips → −{d.flips_to_negative}
                          </span>
                        </div>
                      </div>
                      <div>
                        <div className="mb-1 text-xs uppercase tracking-wide text-zinc-500">
                          Δ sentiment by nationality (round 4 − round 1)
                        </div>
                        <div className="flex flex-wrap gap-1 text-xs">
                          {Object.entries(d.nationality_delta_mean)
                            .sort(([, a], [, b]) => b - a)
                            .map(([nat, delta]) => (
                              <span
                                key={nat}
                                className={`rounded px-1.5 py-0.5 ring-1 ${
                                  delta > 0.05
                                    ? "bg-emerald-50 text-emerald-900 ring-emerald-200"
                                    : delta < -0.05
                                    ? "bg-red-50 text-red-900 ring-red-200"
                                    : "bg-zinc-50 text-zinc-700 ring-zinc-200"
                                }`}
                              >
                                {nat}{" "}
                                <span className="font-mono">
                                  {delta > 0 ? "+" : ""}
                                  {delta.toFixed(2)}
                                </span>
                              </span>
                            ))}
                        </div>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>

        {/* Stage 5 — full pipeline + synthesis */}
        <section>
          <h2 className="mb-3 text-lg font-semibold">
            Full pipeline (Stage 5 synthesis) — the CMO-ready report
          </h2>
          <div className="rounded-lg border border-zinc-200 bg-white p-5">
            <p className="mb-3 text-sm text-zinc-600">
              <strong>Reaction</strong>: judge a specific campaign + control alternatives.{" "}
              <strong>Generate</strong>: produce 20 ideas from a goal, then auto-rank a diverse
              subset. Either way, runs Stage 1/2/3/4/5 and saves a Markdown report to{" "}
              <code className="rounded bg-zinc-100 px-1">
                backend/data/runs/&lt;run_id&gt;/report.md
              </code>
              .
            </p>
            <div className="mb-3 inline-flex rounded-md border border-zinc-300 p-0.5 text-xs">
              {(["reaction", "generate"] as const).map((m) => (
                <button
                  key={m}
                  onClick={() => setFullMode(m)}
                  className={`rounded px-3 py-1 ${
                    fullMode === m
                      ? "bg-zinc-900 text-white"
                      : "text-zinc-700 hover:bg-zinc-100"
                  }`}
                >
                  {m}
                </button>
              ))}
            </div>
            {fullMode === "reaction" ? (
              <>
                <label className="text-sm font-medium text-zinc-700">Campaign idea</label>
                <textarea
                  value={fullCampaign}
                  onChange={(e) => setFullCampaign(e.target.value)}
                  rows={2}
                  className="mt-1 w-full rounded-md border border-zinc-300 p-2 text-sm shadow-sm focus:border-zinc-900 focus:outline-none"
                />
                <label className="mt-3 block text-sm font-medium text-zinc-700">
                  Control alternatives ({fullAlternatives.length}/3)
                </label>
                <div className="mt-1 space-y-2">
                  {fullAlternatives.map((alt, i) => (
                    <div key={i} className="flex items-start gap-2">
                      <textarea
                        value={alt}
                        rows={2}
                        onChange={(e) => {
                          const next = [...fullAlternatives];
                          next[i] = e.target.value;
                          setFullAlternatives(next);
                        }}
                        className="w-full rounded-md border border-zinc-300 p-2 text-sm shadow-sm focus:border-zinc-900 focus:outline-none"
                      />
                      <button
                        onClick={() =>
                          setFullAlternatives(fullAlternatives.filter((_, j) => j !== i))
                        }
                        className="mt-1 rounded px-2 py-1 text-xs text-zinc-500 hover:text-red-600"
                      >
                        remove
                      </button>
                    </div>
                  ))}
                </div>
              </>
            ) : (
              <>
                <label className="text-sm font-medium text-zinc-700">Marketing goal</label>
                <textarea
                  value={fullGoal}
                  onChange={(e) => setFullGoal(e.target.value)}
                  rows={3}
                  className="mt-1 w-full rounded-md border border-zinc-300 p-2 text-sm shadow-sm focus:border-zinc-900 focus:outline-none"
                />
                <label className="mt-3 block text-xs text-zinc-600">
                  ideas to evaluate downstream:{" "}
                  <input
                    type="number"
                    min={2}
                    max={10}
                    value={fullTopN}
                    onChange={(e) => setFullTopN(Number(e.target.value) || 6)}
                    className="ml-1 w-12 rounded border border-zinc-300 px-2 py-1 text-xs"
                  />{" "}
                  (Stage 1 produces 20 — diversity-selected for Stages 2-5)
                </label>
              </>
            )}
            <div className="mt-3 flex flex-wrap items-center gap-3">
              {fullMode === "reaction" && (
                <button
                  onClick={() =>
                    fullAlternatives.length < 3 && setFullAlternatives([...fullAlternatives, ""])
                  }
                  disabled={fullAlternatives.length >= 3}
                  className="rounded border border-zinc-300 px-3 py-1 text-xs text-zinc-700 hover:bg-zinc-50 disabled:opacity-40"
                >
                  + add alternative
                </button>
              )}
              <label className="ml-auto text-xs text-zinc-600">
                stakes n:{" "}
                <input
                  type="number"
                  min={20}
                  max={200}
                  value={fullSampleSize}
                  onChange={(e) => setFullSampleSize(Number(e.target.value) || 80)}
                  className="ml-1 w-16 rounded border border-zinc-300 px-2 py-1 text-xs"
                />
              </label>
              <label className="text-xs text-zinc-600">
                rounds:{" "}
                <input
                  type="number"
                  min={2}
                  max={6}
                  value={fullRounds}
                  onChange={(e) => setFullRounds(Number(e.target.value) || 4)}
                  className="ml-1 w-12 rounded border border-zinc-300 px-2 py-1 text-xs"
                />
              </label>
              <label className="text-xs text-zinc-600">
                network:{" "}
                <input
                  type="number"
                  min={10}
                  max={80}
                  value={fullNetSize}
                  onChange={(e) => setFullNetSize(Number(e.target.value) || 50)}
                  className="ml-1 w-12 rounded border border-zinc-300 px-2 py-1 text-xs"
                />
              </label>
              <button
                onClick={runFull}
                disabled={
                  fullRunning ||
                  (fullMode === "reaction" ? fullCampaign.trim().length < 4 : fullGoal.trim().length < 4)
                }
                className="rounded-md bg-zinc-900 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-zinc-800 disabled:cursor-not-allowed disabled:bg-zinc-400"
              >
                {fullRunning ? "Running 4 stages…" : "Run full pipeline"}
              </button>
            </div>
            {fullError && (
              <div className="mt-3 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
                {fullError}
              </div>
            )}
            {(fullRunning || fullProgress.length > 0) && (
              <div className="mt-3 rounded-md border border-zinc-200 bg-zinc-50 p-3">
                <div className="mb-1 flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-zinc-700">
                  <span
                    className={`inline-block h-2 w-2 rounded-full ${
                      fullRunning ? "animate-pulse bg-emerald-500" : "bg-zinc-400"
                    }`}
                  />
                  live progress (SSE)
                </div>
                <ol className="space-y-1 font-mono text-xs text-zinc-700">
                  {fullProgress.map((line, i) => (
                    <li key={i} className="flex items-baseline gap-2">
                      <span className="text-zinc-400">{i + 1}.</span>
                      <span>{line}</span>
                    </li>
                  ))}
                </ol>
              </div>
            )}
          </div>

          {fullResult && (
            <div className="mt-4 space-y-4">
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
                <Stat label="Ideas" value={fullResult.ideas.length} />
                <Stat label="Duration" value={`${fullResult.duration_s.toFixed(2)}s`} />
                <Stat
                  label="Stage 2"
                  value={`$${(fullResult.stage_costs.stage2 ?? 0).toFixed(3)}`}
                />
                <Stat
                  label="Stage 3+4"
                  value={`$${(
                    (fullResult.stage_costs.stage3 ?? 0) +
                    (fullResult.stage_costs.stage4 ?? 0)
                  ).toFixed(3)}`}
                />
                <Stat
                  label="Total"
                  value={`$${fullResult.total_cost_usd.toFixed(4)}`}
                />
              </div>

              {fullResult.generated_pool && fullResult.generated_pool.length > 0 && (
                <div className="rounded-lg border border-zinc-200 bg-white p-4">
                  <h3 className="mb-2 text-sm font-semibold uppercase tracking-wide text-zinc-700">
                    Stage 1 — generated pool ({fullResult.generated_pool.length} ideas, top{" "}
                    {fullResult.ideas.length} fed downstream)
                  </h3>
                  <ul className="grid gap-1 text-xs sm:grid-cols-2">
                    {fullResult.generated_pool.map((g) => {
                      const downstream = fullResult.ideas.find((i) => i.id === g.id);
                      return (
                        <li
                          key={g.id}
                          className={`rounded border p-2 ${
                            downstream
                              ? "border-emerald-200 bg-emerald-50"
                              : "border-zinc-100 bg-zinc-50"
                          }`}
                        >
                          <div className="flex items-baseline gap-1">
                            {g.angle && (
                              <span className="rounded bg-zinc-200 px-1.5 py-0.5 text-[10px] font-medium text-zinc-700">
                                {g.angle}
                              </span>
                            )}
                            {downstream && (
                              <span className="rounded bg-emerald-600 px-1.5 py-0.5 text-[10px] font-medium text-white">
                                ↓ downstream
                              </span>
                            )}
                          </div>
                          <p className="mt-1 text-zinc-800">{g.text}</p>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              )}

              <div className="rounded-lg border border-zinc-200 bg-white p-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <h3 className="text-sm font-semibold uppercase tracking-wide text-zinc-700">
                    Verdict
                  </h3>
                  <span className="rounded-full bg-sky-100 px-3 py-1 text-xs font-medium text-sky-900 ring-1 ring-sky-300">
                    confidence: {fullResult.confidence}
                  </span>
                </div>
                <ol className="mt-3 space-y-3">
                  {fullResult.ranked_ideas.map((r) => (
                    <li
                      key={r.idea_id}
                      className="rounded-md border border-zinc-100 bg-zinc-50 p-3"
                    >
                      <div className="flex flex-wrap items-baseline justify-between gap-2">
                        <div className="flex items-baseline gap-2">
                          <span className="text-lg font-semibold text-zinc-900">
                            #{r.rank}
                          </span>
                          <span className="font-mono text-xs text-zinc-500">{r.idea_id}</span>
                          <span className="text-sm font-medium text-zinc-800">
                            {r.headline}
                          </span>
                        </div>
                        <span className="rounded bg-emerald-600 px-2 py-0.5 text-xs font-medium text-white">
                          score {r.score.toFixed(2)}
                        </span>
                      </div>
                      <p className="mt-1 text-xs italic text-zinc-600">{r.text}</p>
                      <div className="mt-2 grid gap-2 sm:grid-cols-2">
                        <div>
                          <div className="text-[10px] uppercase tracking-wide text-emerald-700">
                            strengths
                          </div>
                          <ul className="mt-1 list-disc space-y-0.5 pl-4 text-xs text-zinc-700">
                            {r.strengths.map((s, i) => (
                              <li key={i}>{s}</li>
                            ))}
                          </ul>
                        </div>
                        <div>
                          <div className="text-[10px] uppercase tracking-wide text-red-700">
                            risks
                          </div>
                          <ul className="mt-1 list-disc space-y-0.5 pl-4 text-xs text-zinc-700">
                            {r.risks.map((s, i) => (
                              <li key={i}>{s}</li>
                            ))}
                          </ul>
                        </div>
                      </div>
                    </li>
                  ))}
                </ol>
              </div>

              <div className="grid gap-3 lg:grid-cols-2">
                <div className="rounded-lg border border-zinc-200 bg-white p-4">
                  <h3 className="mb-2 text-sm font-semibold uppercase tracking-wide text-zinc-700">
                    Key insights
                  </h3>
                  <ul className="list-disc space-y-1 pl-5 text-sm text-zinc-800">
                    {fullResult.key_insights.map((s, i) => (
                      <li key={i}>{s}</li>
                    ))}
                  </ul>
                </div>
                <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
                  <h3 className="mb-2 text-sm font-semibold uppercase tracking-wide text-amber-900">
                    What to keep an eye on
                  </h3>
                  <ul className="list-disc space-y-1 pl-5 text-sm text-amber-900">
                    {fullResult.watch_outs.map((s, i) => (
                      <li key={i}>{s}</li>
                    ))}
                  </ul>
                </div>
              </div>

              <div className="rounded-lg border border-zinc-200 bg-white">
                <div className="flex items-center justify-between border-b border-zinc-100 px-4 py-3">
                  <h3 className="text-sm font-semibold uppercase tracking-wide text-zinc-700">
                    Markdown report
                  </h3>
                  <button
                    onClick={() => setShowRawMarkdown((v) => !v)}
                    className="text-xs text-zinc-500 hover:text-zinc-900"
                  >
                    {showRawMarkdown ? "show preview" : "show raw"}
                  </button>
                </div>
                <pre className="max-h-[28rem] overflow-auto whitespace-pre-wrap p-4 text-xs leading-relaxed text-zinc-800">
                  {fullResult.markdown_report}
                </pre>
                <div className="border-t border-zinc-100 px-4 py-2 text-xs text-zinc-500">
                  saved to <code>{fullResult.markdown_path}</code>
                </div>
              </div>
            </div>
          )}
        </section>

        {/* Recent runs */}
        {recent.length > 0 && (
          <section>
            <h2 className="mb-3 text-lg font-semibold">Recent runs</h2>
            <div className="overflow-hidden rounded-lg border border-zinc-200 bg-white">
              <table className="w-full text-sm">
                <thead className="bg-zinc-50 text-xs uppercase tracking-wide text-zinc-500">
                  <tr>
                    <th className="px-4 py-2 text-left">Run</th>
                    <th className="px-4 py-2 text-left">Idea</th>
                    <th className="px-4 py-2 text-left">Status</th>
                    <th className="px-4 py-2 text-right">Cost</th>
                    <th className="px-4 py-2 text-left">Created</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-zinc-100">
                  {recent.map((r) => (
                    <tr key={r.id}>
                      <td className="px-4 py-2 font-mono text-xs text-zinc-500">
                        {r.id.slice(0, 8)}
                      </td>
                      <td className="px-4 py-2 max-w-md truncate text-zinc-800">
                        {r.idea ?? "—"}
                      </td>
                      <td className="px-4 py-2">
                        <span
                          className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                            r.status === "complete"
                              ? "bg-emerald-50 text-emerald-800 ring-1 ring-emerald-200"
                              : r.status === "failed"
                              ? "bg-red-50 text-red-800 ring-1 ring-red-200"
                              : "bg-zinc-100 text-zinc-700"
                          }`}
                        >
                          {r.status}
                        </span>
                      </td>
                      <td className="px-4 py-2 text-right tabular-nums text-zinc-600">
                        ${r.total_cost_usd.toFixed(4)}
                      </td>
                      <td className="px-4 py-2 text-xs text-zinc-500">
                        {new Date(r.created_at).toLocaleString()}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        )}
      </div>

      <footer className="mx-auto max-w-6xl px-6 pb-10 text-xs text-zinc-500">
        Backend: <code>{API}</code> · Mock LLM mode keeps cost at $0.00 ·{" "}
        Set <code>USE_REAL_LLM=true</code> in <code>backend/.env</code> when you&apos;re ready
        to spend.
      </footer>
    </main>
  );
}

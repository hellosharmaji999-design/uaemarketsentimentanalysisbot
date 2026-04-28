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
    loadSummary();
    loadRecent();
  }, []);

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

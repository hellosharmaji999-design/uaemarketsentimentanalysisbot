"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api, AgentSummary } from "@/lib/api";

const NATIONALITIES = [
  "emirati",
  "western_expat",
  "arab_expat",
  "south_asian_professional",
  "south_asian_working_class",
  "filipino_se_asian",
  "other",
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
  const [sampleSize, setSampleSize] = useState(80);
  const [rounds, setRounds] = useState(4);
  const [networkSize, setNetworkSize] = useState(50);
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
              sample_size: sampleSize,
              rounds,
              network_size: networkSize,
            }
          : {
              mode,
              goal_text: goal,
              brand_context: brand || undefined,
              target_segments: segments.length ? segments : undefined,
              language_constraints: languages.length ? languages : undefined,
              top_n: topN,
              sample_size: sampleSize,
              rounds,
              network_size: networkSize,
            };
      const res = await api.startFull(body);
      router.push(`/runs/${res.run_id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setSubmitting(false);
    }
  }

  return (
    <main className="mx-auto max-w-3xl px-6 py-10">
      <h1 className="text-2xl font-semibold tracking-tight">New brief</h1>
      <p className="mt-1 text-sm text-zinc-600">
        Submit a campaign or a goal and the engine runs all five pipeline stages against the
        synthetic UAE population
        {summary && <span className="font-medium"> ({summary.total} agents)</span>}.
      </p>

      <div className="mt-6 rounded-lg border border-zinc-200 bg-white p-5">
        <div className="mb-4 inline-flex rounded-md border border-zinc-300 p-0.5 text-sm">
          {(["reaction", "generate"] as const).map((m) => (
            <button
              key={m}
              onClick={() => setMode(m)}
              className={`rounded px-3 py-1 ${
                mode === m
                  ? "bg-zinc-900 text-white"
                  : "text-zinc-700 hover:bg-zinc-100"
              }`}
            >
              {m}
            </button>
          ))}
          <span className="ml-3 self-center text-xs text-zinc-500">
            {mode === "reaction"
              ? "judge a specific campaign"
              : "produce 20 ideas from a goal, auto-rank a diverse subset"}
          </span>
        </div>

        {mode === "reaction" ? (
          <>
            <label className="text-sm font-medium text-zinc-700">Campaign</label>
            <textarea
              value={campaign}
              onChange={(e) => setCampaign(e.target.value)}
              rows={3}
              className="mt-1 w-full rounded-md border border-zinc-300 p-2 text-sm shadow-sm focus:border-zinc-900 focus:outline-none"
            />
            <div className="mt-2 flex flex-wrap gap-2">
              {PRESETS.map((p) => (
                <button
                  key={p.label}
                  onClick={() => setCampaign(p.text)}
                  className="rounded-full border border-zinc-200 bg-zinc-50 px-3 py-1 text-xs text-zinc-700 hover:bg-zinc-100"
                >
                  {p.label}
                </button>
              ))}
            </div>
          </>
        ) : (
          <>
            <label className="text-sm font-medium text-zinc-700">Marketing goal</label>
            <textarea
              value={goal}
              onChange={(e) => setGoal(e.target.value)}
              rows={3}
              className="mt-1 w-full rounded-md border border-zinc-300 p-2 text-sm shadow-sm focus:border-zinc-900 focus:outline-none"
            />
            <label className="mt-3 block text-xs text-zinc-600">
              ideas to evaluate downstream:{" "}
              <input
                type="number"
                min={2}
                max={10}
                value={topN}
                onChange={(e) => setTopN(Number(e.target.value) || 6)}
                className="ml-1 w-12 rounded border border-zinc-300 px-2 py-1 text-xs"
              />
            </label>
          </>
        )}

        <details className="mt-5">
          <summary className="cursor-pointer select-none text-xs font-medium uppercase tracking-wide text-zinc-500">
            Optional context
          </summary>
          <div className="mt-3 space-y-3">
            <div>
              <label className="text-sm font-medium text-zinc-700">Brand context</label>
              <textarea
                value={brand}
                onChange={(e) => setBrand(e.target.value)}
                rows={2}
                className="mt-1 w-full rounded-md border border-zinc-300 p-2 text-sm shadow-sm focus:border-zinc-900 focus:outline-none"
              />
            </div>
            <div>
              <div className="text-sm font-medium text-zinc-700">Target segments</div>
              <div className="mt-1 flex flex-wrap gap-1">
                {NATIONALITIES.map((n) => (
                  <button
                    key={n}
                    onClick={() => toggle(segments, n, setSegments)}
                    className={`rounded-full border px-2.5 py-0.5 text-xs ${
                      segments.includes(n)
                        ? "border-emerald-300 bg-emerald-50 text-emerald-900"
                        : "border-zinc-200 bg-white text-zinc-700"
                    }`}
                  >
                    {n}
                  </button>
                ))}
              </div>
            </div>
            <div>
              <div className="text-sm font-medium text-zinc-700">Language constraints</div>
              <div className="mt-1 flex flex-wrap gap-1">
                {LANGUAGES.map((l) => (
                  <button
                    key={l}
                    onClick={() => toggle(languages, l, setLanguages)}
                    className={`rounded-full border px-2.5 py-0.5 text-xs ${
                      languages.includes(l)
                        ? "border-emerald-300 bg-emerald-50 text-emerald-900"
                        : "border-zinc-200 bg-white text-zinc-700"
                    }`}
                  >
                    {l}
                  </button>
                ))}
              </div>
            </div>
            <div className="grid grid-cols-3 gap-3 text-xs text-zinc-600">
              <label>
                stakes n
                <input
                  type="number"
                  min={20}
                  max={200}
                  value={sampleSize}
                  onChange={(e) => setSampleSize(Number(e.target.value) || 80)}
                  className="mt-1 w-full rounded border border-zinc-300 px-2 py-1"
                />
              </label>
              <label>
                rounds
                <input
                  type="number"
                  min={2}
                  max={6}
                  value={rounds}
                  onChange={(e) => setRounds(Number(e.target.value) || 4)}
                  className="mt-1 w-full rounded border border-zinc-300 px-2 py-1"
                />
              </label>
              <label>
                network
                <input
                  type="number"
                  min={10}
                  max={80}
                  value={networkSize}
                  onChange={(e) => setNetworkSize(Number(e.target.value) || 50)}
                  className="mt-1 w-full rounded border border-zinc-300 px-2 py-1"
                />
              </label>
            </div>
          </div>
        </details>

        {error && (
          <div className="mt-3 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
            {error}
          </div>
        )}

        <div className="mt-5 flex items-center justify-between">
          <span className="text-xs text-zinc-500">
            on submit you&apos;ll redirect to the run page with live progress
          </span>
          <button
            onClick={submit}
            disabled={
              submitting ||
              (mode === "reaction"
                ? campaign.trim().length < 4
                : goal.trim().length < 4)
            }
            className="rounded-md bg-zinc-900 px-5 py-2 text-sm font-medium text-white shadow-sm hover:bg-zinc-800 disabled:cursor-not-allowed disabled:bg-zinc-400"
          >
            {submitting ? "Starting…" : "Run pipeline"}
          </button>
        </div>
      </div>
    </main>
  );
}

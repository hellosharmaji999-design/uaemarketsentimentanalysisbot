"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, RunListItem } from "@/lib/api";

export default function RunsIndex() {
  const [runs, setRuns] = useState<RunListItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listRuns(50)
      .then(setRuns)
      .catch((e) => setError(e.message));
  }, []);

  return (
    <main className="mx-auto max-w-5xl px-6 py-10">
      <div className="flex items-baseline justify-between">
        <h1 className="text-2xl font-semibold tracking-tight">Runs</h1>
        <Link
          href="/"
          className="rounded-md bg-zinc-900 px-3 py-1.5 text-sm font-medium text-white"
        >
          New brief
        </Link>
      </div>
      <p className="mt-1 text-sm text-zinc-600">
        All past pipeline runs. Click any row to view stages, ranked report, segment grid, and map.
      </p>

      {error && (
        <div className="mt-4 rounded border border-red-200 bg-red-50 p-3 text-sm text-red-800">
          {error}
        </div>
      )}

      <div className="mt-6 overflow-hidden rounded-lg border border-zinc-200 bg-white">
        <table className="w-full text-sm">
          <thead className="bg-zinc-50 text-xs uppercase tracking-wide text-zinc-500">
            <tr>
              <th className="px-4 py-2 text-left">Run</th>
              <th className="px-4 py-2 text-left">Brief</th>
              <th className="px-4 py-2 text-left">Status</th>
              <th className="px-4 py-2 text-left">Validation</th>
              <th className="px-4 py-2 text-right">Cost</th>
              <th className="px-4 py-2 text-left">Created</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-100">
            {runs === null && (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-zinc-500">
                  loading…
                </td>
              </tr>
            )}
            {runs && runs.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-zinc-500">
                  no runs yet — submit a brief from{" "}
                  <Link href="/" className="text-zinc-900 underline">
                    New brief
                  </Link>
                </td>
              </tr>
            )}
            {runs?.map((r) => (
              <tr key={r.id} className="hover:bg-zinc-50">
                <td className="px-4 py-2">
                  <Link
                    href={`/runs/${r.id}`}
                    className="font-mono text-xs text-zinc-900 underline-offset-2 hover:underline"
                  >
                    {r.id.slice(0, 10)}
                  </Link>
                </td>
                <td className="max-w-md truncate px-4 py-2 text-zinc-800">
                  {r.idea ?? "—"}
                </td>
                <td className="px-4 py-2">
                  <span
                    className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                      r.status === "complete"
                        ? "bg-emerald-50 text-emerald-800 ring-1 ring-emerald-200"
                        : r.status === "running"
                        ? "bg-sky-50 text-sky-800 ring-1 ring-sky-200"
                        : r.status === "failed"
                        ? "bg-red-50 text-red-800 ring-1 ring-red-200"
                        : "bg-zinc-100 text-zinc-700"
                    }`}
                  >
                    {r.status}
                  </span>
                </td>
                <td className="px-4 py-2 text-xs text-zinc-600">{r.validation_status}</td>
                <td className="px-4 py-2 text-right tabular-nums text-zinc-700">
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
    </main>
  );
}

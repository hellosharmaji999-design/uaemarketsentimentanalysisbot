"use client";

import { useEffect, useState } from "react";
import { api, AgentDetail, AgentListItem } from "@/lib/api";

export type AgentInspectorProps = {
  filter:
    | { nationality?: string; archetype?: string; emirate?: string; title: string }
    | null;
  onClose: () => void;
};

export function AgentInspector({ filter, onClose }: AgentInspectorProps) {
  const [agents, setAgents] = useState<AgentListItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<AgentDetail | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  useEffect(() => {
    if (!filter) return;
    setAgents([]);
    setSelected(null);
    setError(null);
    api
      .listAgents({
        nationality: filter.nationality,
        archetype: filter.archetype,
        emirate: filter.emirate,
        limit: 12,
      })
      .then(setAgents)
      .catch((e) => setError(e.message));
  }, [filter]);

  if (!filter) return null;

  const openDetail = async (id: string) => {
    setLoadingDetail(true);
    setSelected(null);
    try {
      setSelected(await api.getAgent(id));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoadingDetail(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/40 p-6 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="relative w-full max-w-3xl rounded-lg bg-white shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between border-b border-zinc-100 px-5 py-3">
          <div>
            <div className="text-xs uppercase tracking-wide text-zinc-500">Agent inspector</div>
            <div className="text-sm font-semibold text-zinc-900">{filter.title}</div>
          </div>
          <button
            onClick={onClose}
            className="rounded px-2 py-1 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700"
          >
            close
          </button>
        </div>
        <div className="grid gap-0 sm:grid-cols-[14rem_1fr]">
          <div className="max-h-[28rem] overflow-y-auto border-r border-zinc-100">
            {error && (
              <div className="m-3 rounded border border-red-200 bg-red-50 p-2 text-xs text-red-800">
                {error}
              </div>
            )}
            {agents.length === 0 && !error && (
              <div className="p-3 text-xs text-zinc-500">loading…</div>
            )}
            <ul>
              {agents.map((a) => (
                <li key={a.id}>
                  <button
                    onClick={() => openDetail(a.id)}
                    className={`block w-full px-3 py-2 text-left text-xs hover:bg-zinc-50 ${
                      selected?.id === a.id ? "bg-emerald-50" : ""
                    }`}
                  >
                    <div className="font-mono text-zinc-500">{a.id.slice(0, 8)}</div>
                    <div className="mt-0.5 text-zinc-800">
                      {a.nationality} · {a.archetype}
                    </div>
                    <div className="text-zinc-500">
                      {a.emirate} · {a.income_tier} · {a.primary_language}
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          </div>
          <div className="max-h-[28rem] overflow-y-auto p-4 text-sm">
            {loadingDetail && <div className="text-xs text-zinc-500">loading agent…</div>}
            {!selected && !loadingDetail && (
              <div className="text-xs text-zinc-500">
                Pick an agent on the left to read their persona narrative.
              </div>
            )}
            {selected && (
              <>
                <div className="mb-3 flex flex-wrap gap-1 text-xs">
                  <span className="rounded bg-zinc-100 px-1.5 py-0.5">{selected.nationality}</span>
                  <span className="rounded bg-zinc-100 px-1.5 py-0.5">{selected.archetype}</span>
                  <span className="rounded bg-zinc-100 px-1.5 py-0.5">{selected.emirate}</span>
                  <span className="rounded bg-zinc-100 px-1.5 py-0.5">{selected.income_tier}</span>
                  <span className="rounded bg-zinc-100 px-1.5 py-0.5">
                    {selected.primary_language}
                  </span>
                  <span className="rounded bg-zinc-100 px-1.5 py-0.5">{selected.residency}</span>
                </div>
                <p className="whitespace-pre-line text-zinc-800">{selected.narrative}</p>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { api, RunListItem } from "@/lib/api";
import { StatusPill } from "@/components/StatusPill";

type Filter = "all" | "complete" | "running" | "failed";

export default function RunsIndex() {
  const [runs, setRuns] = useState<RunListItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>("all");
  const [search, setSearch] = useState("");

  useEffect(() => {
    api
      .listRuns(50)
      .then(setRuns)
      .catch((e) => setError(e.message));
  }, []);

  const filtered = useMemo(() => {
    if (!runs) return null;
    let rows = runs;
    if (filter !== "all") rows = rows.filter((r) => r.status === filter);
    const q = search.trim().toLowerCase();
    if (q) {
      rows = rows.filter(
        (r) =>
          r.id.toLowerCase().includes(q) ||
          (r.idea ?? "").toLowerCase().includes(q),
      );
    }
    return rows;
  }, [runs, filter, search]);

  return (
    <div className="page">
      <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between" }}>
        <div>
          <div className="eyebrow">Runs</div>
          <h1 style={{ fontSize: 32, fontWeight: 600, letterSpacing: "-0.02em", marginTop: 8 }}>
            All pipeline runs
          </h1>
          <p style={{ fontSize: 14, color: "var(--ink-2)", marginTop: 6 }}>
            <span className="tnum">{runs?.length ?? 0}</span> runs · click any row to view stages,
            ranked report, segment grid, and map.
          </p>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <Link href="/" className="btn primary">
            + New brief
          </Link>
        </div>
      </div>

      {error && (
        <div
          style={{
            marginTop: 16,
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

      {/* Filters bar */}
      <div
        style={{
          display: "flex",
          gap: 8,
          alignItems: "center",
          marginTop: 24,
          paddingBottom: 14,
          borderBottom: "1px solid var(--hairline)",
        }}
      >
        {(
          [
            { id: "all", label: "All" },
            { id: "complete", label: "Complete" },
            { id: "running", label: "Running" },
            { id: "failed", label: "Failed" },
          ] as { id: Filter; label: string }[]
        ).map((t) => (
          <button
            key={t.id}
            className={`chip ${filter === t.id ? "active" : ""}`}
            onClick={() => setFilter(t.id)}
          >
            {t.label}
          </button>
        ))}
        <div style={{ width: 1, height: 18, background: "var(--hairline)", margin: "0 4px" }} />
        <span className="chip" style={{ cursor: "default" }}>Mode: any</span>
        <span className="chip" style={{ cursor: "default" }}>Last 50</span>
        <div style={{ flex: 1 }} />
        <input
          className="input"
          placeholder="Search by id or brief…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          style={{ width: 280, padding: "7px 12px", fontSize: 13 }}
        />
      </div>

      {/* Table */}
      <div className="card flush" style={{ marginTop: 16, overflow: "hidden" }}>
        <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
          <thead>
            <tr style={{ background: "var(--surface-2)", borderBottom: "1px solid var(--hairline)" }}>
              {["Run", "Brief", "Status", "Validation", "Cost (USD)", "Created"].map((h, i) => (
                <th
                  key={h}
                  className={i === 4 ? "num" : ""}
                  style={{
                    padding: "10px 16px",
                    textAlign: i === 4 ? "right" : "left",
                    fontSize: 11,
                    fontWeight: 500,
                    textTransform: "uppercase",
                    letterSpacing: ".08em",
                    color: "var(--ink-2)",
                  }}
                >
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filtered === null && (
              <tr>
                <td
                  colSpan={6}
                  style={{ padding: "24px 16px", color: "var(--ink-3)", fontSize: 12 }}
                >
                  loading…
                </td>
              </tr>
            )}
            {filtered && filtered.length === 0 && (
              <tr>
                <td
                  colSpan={6}
                  style={{ padding: "24px 16px", color: "var(--ink-3)", fontSize: 12 }}
                >
                  no runs yet — start one from{" "}
                  <Link href="/" style={{ color: "var(--accent)" }}>
                    New brief
                  </Link>
                </td>
              </tr>
            )}
            {filtered?.map((r, i) => (
              <RunRow key={r.id} r={r} last={i === filtered.length - 1} />
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function RunRow({ r, last }: { r: RunListItem; last: boolean }) {
  const [hover, setHover] = useState(false);
  return (
    <tr
      onMouseEnter={() => setHover(true)}
      onMouseLeave={() => setHover(false)}
      style={{
        borderBottom: last ? "none" : "1px solid var(--hairline-2)",
        background: hover ? "var(--surface-2)" : "transparent",
        cursor: "pointer",
        transition: "background var(--dur-fast) var(--ease-out)",
      }}
    >
      <td style={{ padding: 0 }}>
        <Link
          href={`/runs/${r.id}`}
          style={{
            display: "block",
            padding: "12px 16px",
            fontFamily: "var(--font-mono)",
            fontSize: 12,
            color: "var(--ink)",
            textDecoration: "none",
          }}
        >
          {r.id.slice(0, 12)}
        </Link>
      </td>
      <td
        style={{
          padding: "12px 16px",
          maxWidth: 380,
          overflow: "hidden",
          textOverflow: "ellipsis",
          whiteSpace: "nowrap",
          color: "var(--ink)",
        }}
      >
        <Link href={`/runs/${r.id}`} style={{ color: "inherit", textDecoration: "none" }}>
          {r.idea ?? "—"}
        </Link>
      </td>
      <td style={{ padding: "12px 16px" }}>
        <StatusPill status={r.status} />
      </td>
      <td style={{ padding: "12px 16px" }}>
        <span style={{ fontSize: 12, color: "var(--ink-2)" }}>{r.validation_status}</span>
      </td>
      <td
        className="num tnum"
        style={{
          padding: "12px 16px",
          textAlign: "right",
          fontFamily: "var(--font-mono)",
          color: "var(--ink-2)",
        }}
      >
        ${r.total_cost_usd.toFixed(4)}
      </td>
      <td style={{ padding: "12px 16px", color: "var(--ink-2)", fontSize: 12 }}>
        {new Date(r.created_at).toLocaleString()}
      </td>
    </tr>
  );
}

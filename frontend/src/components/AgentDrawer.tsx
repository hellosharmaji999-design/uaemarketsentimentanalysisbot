"use client";

import { useEffect, useState } from "react";
import { api, AgentDetail, AgentListItem } from "@/lib/api";

export type AgentDrawerFilter = {
  nationality?: string;
  archetype?: string;
  emirate?: string;
  title: string;
};

export type AgentDrawerProps = {
  open: boolean;
  filter: AgentDrawerFilter | null;
  onClose: () => void;
};

export function AgentDrawer({ open, filter, onClose }: AgentDrawerProps) {
  const [agents, setAgents] = useState<AgentListItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<AgentDetail | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  // Re-fetch when filter changes (and drawer is open).
  useEffect(() => {
    if (!open || !filter) return;
    /* eslint-disable react-hooks/set-state-in-effect */
    setAgents([]);
    setSelectedId(null);
    setDetail(null);
    setError(null);
    /* eslint-enable react-hooks/set-state-in-effect */
    api
      .listAgents({
        nationality: filter.nationality,
        archetype: filter.archetype,
        emirate: filter.emirate,
        limit: 12,
      })
      .then((rows) => {
        setAgents(rows);
        if (rows[0]) {
          setSelectedId(rows[0].id);
          loadDetail(rows[0].id);
        }
      })
      .catch((e: Error) => setError(e.message));
  }, [open, filter]);

  // Lock body scroll while open.
  useEffect(() => {
    if (!open) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = prev;
    };
  }, [open]);

  // ESC to close.
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  async function loadDetail(id: string) {
    setLoadingDetail(true);
    setDetail(null);
    try {
      const d = await api.getAgent(id);
      setDetail(d);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoadingDetail(false);
    }
  }

  if (!open || !filter) return null;

  return (
    <>
      <div
        onClick={onClose}
        style={{
          position: "fixed",
          inset: 0,
          background: "rgba(10,10,10,0.32)",
          backdropFilter: "blur(2px)",
          zIndex: 40,
          animation: "fadeIn 200ms var(--ease-out)",
        }}
      />
      <aside
        style={{
          position: "fixed",
          top: 0,
          right: 0,
          bottom: 0,
          width: 540,
          maxWidth: "92vw",
          background: "var(--surface)",
          boxShadow: "var(--sh-4)",
          zIndex: 41,
          display: "flex",
          flexDirection: "column",
          borderLeft: "1px solid var(--hairline)",
          animation: "fadeIn 240ms var(--ease-out-expo)",
        }}
      >
        <div
          style={{
            padding: "16px 20px",
            borderBottom: "1px solid var(--hairline)",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
          }}
        >
          <div>
            <div className="eyebrow">Agent inspector</div>
            <div style={{ fontWeight: 500, fontSize: 14, marginTop: 4 }}>{filter.title}</div>
          </div>
          <button className="btn ghost" onClick={onClose} aria-label="Close drawer">
            Close ✕
          </button>
        </div>

        {error && (
          <div
            style={{
              margin: 16,
              padding: 10,
              background: "var(--neg-tint)",
              color: "var(--neg)",
              fontSize: 12,
              borderRadius: 6,
            }}
          >
            {error}
          </div>
        )}

        <div
          style={{
            display: "grid",
            gridTemplateColumns: "200px 1fr",
            flex: 1,
            minHeight: 0,
          }}
        >
          <ul
            className="scroll"
            style={{
              borderRight: "1px solid var(--hairline)",
              overflowY: "auto",
              listStyle: "none",
              margin: 0,
              padding: 0,
              background: "var(--surface-2)",
            }}
          >
            {agents.length === 0 && !error && (
              <li style={{ padding: 14, fontSize: 11, color: "var(--ink-3)" }}>loading…</li>
            )}
            {agents.map((g) => (
              <li
                key={g.id}
                onClick={() => {
                  setSelectedId(g.id);
                  loadDetail(g.id);
                }}
                style={{
                  padding: "10px 14px",
                  borderBottom: "1px solid var(--hairline-2)",
                  background: selectedId === g.id ? "var(--surface)" : "transparent",
                  borderLeft: `3px solid ${
                    selectedId === g.id ? "var(--accent)" : "transparent"
                  }`,
                  cursor: "pointer",
                  transition: "background var(--dur-fast) var(--ease-out)",
                }}
              >
                <div
                  style={{
                    fontFamily: "var(--font-mono)",
                    fontSize: 11,
                    color: "var(--ink-3)",
                  }}
                >
                  {g.id.slice(0, 10)}
                </div>
                <div style={{ fontSize: 12, color: "var(--ink)", marginTop: 2 }}>
                  {g.nationality}
                </div>
                <div style={{ fontSize: 11, color: "var(--ink-2)" }}>
                  {g.emirate} · {g.primary_language}
                </div>
              </li>
            ))}
          </ul>

          <div className="scroll" style={{ overflowY: "auto", padding: 24 }}>
            {loadingDetail && (
              <div style={{ fontSize: 12, color: "var(--ink-3)" }}>loading agent…</div>
            )}
            {!loadingDetail && !detail && (
              <div style={{ fontSize: 12, color: "var(--ink-3)" }}>
                Pick an agent on the left to read their persona narrative.
              </div>
            )}
            {detail && (
              <>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginBottom: 16 }}>
                  {[
                    detail.nationality,
                    detail.archetype,
                    detail.emirate,
                    detail.income_tier,
                    detail.primary_language,
                    detail.residency,
                  ].map((t) => (
                    <span
                      key={t}
                      style={{
                        fontSize: 11,
                        padding: "3px 8px",
                        background: "var(--surface-2)",
                        borderRadius: 3,
                        color: "var(--ink-2)",
                        fontFamily: "var(--font-mono)",
                      }}
                    >
                      {t}
                    </span>
                  ))}
                </div>
                <h3
                  style={{
                    fontSize: 16,
                    fontWeight: 600,
                    letterSpacing: "-0.01em",
                    marginBottom: 12,
                  }}
                >
                  Persona narrative
                </h3>
                <p
                  style={{
                    fontSize: 13,
                    color: "var(--ink)",
                    lineHeight: 1.65,
                    whiteSpace: "pre-line",
                  }}
                >
                  {detail.narrative || "(no narrative on this agent yet — re-seed to render)"}
                </p>
                {detail.behavioral_notes && (
                  <>
                    <h4
                      style={{
                        fontSize: 13,
                        fontWeight: 500,
                        color: "var(--ink-2)",
                        textTransform: "uppercase",
                        letterSpacing: ".06em",
                        marginTop: 22,
                        marginBottom: 8,
                      }}
                    >
                      Behavioral notes
                    </h4>
                    <p
                      style={{
                        fontSize: 13,
                        color: "var(--ink)",
                        lineHeight: 1.65,
                      }}
                    >
                      {detail.behavioral_notes}
                    </p>
                  </>
                )}
              </>
            )}
          </div>
        </div>
      </aside>
    </>
  );
}

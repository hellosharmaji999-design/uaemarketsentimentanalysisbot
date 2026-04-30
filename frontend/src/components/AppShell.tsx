"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, ReactNode } from "react";
import { api, RunListItem } from "@/lib/api";
import { Icon } from "./Icon";
import { SettingsMenu } from "./SettingsMenu";

type NavItem = { id: string; label: string; href: string; icon: string };

const NAV: NavItem[] = [
  { id: "brief", label: "New brief", href: "/", icon: "M12 5v14M5 12h14" },
  { id: "runs",  label: "Runs",      href: "/runs", icon: "M3 6h18M3 12h18M3 18h18" },
  { id: "lab",   label: "Population", href: "/lab", icon: "M4 20a8 8 0 1116 0M12 12a4 4 0 100-8 4 4 0 000 8z" },
  { id: "report",label: "Reports",   href: "/reports", icon: "M5 4h14v16H5zM8 9h8M8 13h8M8 17h5" },
  { id: "settings",label:"Settings", href: "/settings", icon: "M12 8a4 4 0 100 8 4 4 0 000-8zM19 12c0 .7-.1 1.3-.2 2l2 1.6-2 3.4-2.4-1a7 7 0 01-3.4 2L13 22h-2l-.4-2a7 7 0 01-3.4-2l-2.4 1-2-3.4 2-1.6c-.1-.7-.2-1.3-.2-2s.1-1.3.2-2L2.8 8.4l2-3.4 2.4 1A7 7 0 0110.6 4L11 2h2l.4 2a7 7 0 013.4 2l2.4-1 2 3.4-2 1.6c.1.7.2 1.3.2 2z" },
];

function navMatches(href: string, pathname: string): boolean {
  if (href === "/") return pathname === "/";
  return pathname === href || pathname.startsWith(href + "/");
}

function dotColor(status: string): string {
  if (status === "complete") return "var(--pos)";
  if (status === "running") return "var(--info)";
  if (status === "failed") return "var(--neg)";
  return "var(--ink-3)";
}

function buildCrumbs(pathname: string): string[] {
  if (pathname === "/" || pathname === "") return ["Workspace", "New brief"];
  if (pathname === "/runs") return ["Workspace", "Runs"];
  if (pathname.startsWith("/runs/")) {
    const id = pathname.split("/")[2] ?? "";
    const short = id.slice(0, 10);
    return ["Workspace", "Runs", short || "run"];
  }
  // Generic fallback.
  const segs = pathname.split("/").filter(Boolean);
  return ["Workspace", ...segs.map((s) => s.replace(/-/g, " "))];
}

function Sidebar({ pathname, runs }: { pathname: string; runs: RunListItem[] | null }) {
  return (
    <aside className="sb">
      <div className="sb-brand">
        <div className="sb-mark">S</div>
        <div>
          <div className="sb-title">
            Shory<span style={{ color: "var(--accent)" }}>.</span> Sim
          </div>
          <div className="sb-sub">v0.4 · synth-pop</div>
        </div>
      </div>
      <div className="sb-section">Workspace</div>
      {NAV.map((n) => {
        const active = navMatches(n.href, pathname);
        return (
          <Link
            key={n.id}
            href={n.href}
            className={`sb-link ${active ? "active" : ""}`}
          >
            <span className="dot" />
            <Icon d={n.icon} />
            <span>{n.label}</span>
          </Link>
        );
      })}
      <div className="sb-section">Recent runs</div>
      {runs === null && (
        <div style={{ padding: "4px 10px", fontSize: 11, color: "var(--ink-3)" }}>
          loading…
        </div>
      )}
      {runs?.slice(0, 3).map((r) => (
        <Link
          key={r.id}
          href={`/runs/${r.id}`}
          className={`sb-link ${pathname === `/runs/${r.id}` ? "active" : ""}`}
          style={{ fontSize: 12 }}
        >
          <span className="dot" style={{ background: dotColor(r.status) }} />
          <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
            {r.id.slice(0, 10)}
          </span>
        </Link>
      ))}
      {runs && runs.length === 0 && (
        <div style={{ padding: "4px 10px", fontSize: 11, color: "var(--ink-3)" }}>
          no runs yet
        </div>
      )}
      <div className="sb-spacer" />
      <div className="sb-foot">
        <span className="pulse" />
        <span>API · MOCK LLM</span>
      </div>
    </aside>
  );
}

function Topbar({ pathname, useRealLlm }: { pathname: string; useRealLlm: boolean | null }) {
  const crumbs = buildCrumbs(pathname);
  return (
    <div className="topbar">
      <nav className="crumbs">
        {crumbs.map((c, i) => (
          <span key={i} style={{ display: "flex", alignItems: "center", gap: 8 }}>
            {i > 0 && <span className="sep">/</span>}
            {i === crumbs.length - 1 ? <strong>{c}</strong> : <span>{c}</span>}
          </span>
        ))}
      </nav>
      <div className="topbar-right">
        {useRealLlm !== null && (
          <span className={`pill ${useRealLlm ? "warn" : "live"}`}>
            <span className="dot" />
            {useRealLlm ? "Real LLM" : "Mock LLM"}
          </span>
        )}
        <SettingsMenu />
        <div
          aria-label="Account"
          style={{
            width: 28, height: 28, borderRadius: "50%",
            background: "var(--surface-3)", color: "var(--ink-2)",
            display: "grid", placeItems: "center",
            fontSize: 12, fontWeight: 500, fontFamily: "var(--font-display)",
            border: "1px solid var(--hairline)",
          }}
        >
          P
        </div>
      </div>
    </div>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname() || "/";
  const [runs, setRuns] = useState<RunListItem[] | null>(null);
  const [useRealLlm, setUseRealLlm] = useState<boolean | null>(null);

  useEffect(() => {
    api.listRuns(8).then(setRuns).catch(() => setRuns([]));
    api.health().then((h) => setUseRealLlm(h.use_real_llm)).catch(() => {});
  }, [pathname]);

  return (
    <div className="app">
      <Sidebar pathname={pathname} runs={runs} />
      <div className="main">
        <Topbar pathname={pathname} useRealLlm={useRealLlm} />
        <main>{children}</main>
      </div>
    </div>
  );
}

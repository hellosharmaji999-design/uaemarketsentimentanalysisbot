// shell.jsx — Sidebar, topbar, status pill, and small primitives.

const { useState, useEffect, useMemo, useRef, useCallback } = React;

const Mark = () => (
  <div className="sb-brand">
    <div className="sb-mark">S</div>
    <div>
      <div className="sb-title">Shory<span style={{color:"var(--accent)"}}>.</span> Sim</div>
      <div className="sb-sub">v0.4 · synth-pop</div>
    </div>
  </div>
);

const NAV = [
  { id: "brief", label: "New brief", icon: "M12 5v14M5 12h14" },
  { id: "runs",  label: "Runs",      icon: "M3 6h18M3 12h18M3 18h18" },
  { id: "lab",   label: "Population", icon: "M4 20a8 8 0 1116 0M12 12a4 4 0 100-8 4 4 0 000 8z" },
  { id: "report",label: "Reports",   icon: "M5 4h14v16H5zM8 9h8M8 13h8M8 17h5" },
  { id: "settings",label:"Settings", icon: "M12 8a4 4 0 100 8 4 4 0 000-8zM19 12c0 .7-.1 1.3-.2 2l2 1.6-2 3.4-2.4-1a7 7 0 01-3.4 2L13 22h-2l-.4-2a7 7 0 01-3.4-2l-2.4 1-2-3.4 2-1.6c-.1-.7-.2-1.3-.2-2s.1-1.3.2-2L2.8 8.4l2-3.4 2.4 1A7 7 0 0110.6 4L11 2h2l.4 2a7 7 0 013.4 2l2.4-1 2 3.4-2 1.6c.1.7.2 1.3.2 2z" },
];

function Icon({ d, size = 16 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none"
      stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"
      style={{ flex: "0 0 auto", opacity: .85 }}>
      <path d={d} />
    </svg>
  );
}

function Sidebar({ route, onRoute }) {
  return (
    <aside className="sb">
      <Mark />
      <div className="sb-section">Workspace</div>
      {NAV.map(n => (
        <a key={n.id}
           className={`sb-link ${route === n.id ? "active" : ""}`}
           onClick={() => onRoute(n.id)}>
          <span className="dot" />
          <Icon d={n.icon} />
          <span>{n.label}</span>
        </a>
      ))}
      <div className="sb-section">Recent runs</div>
      {window.SIM.RUNS_LIST.slice(0, 3).map(r => (
        <a key={r.id} className="sb-link" onClick={() => onRoute("run", r.id)}
           style={{ fontSize: 12 }}>
          <span className="dot" style={{ background: r.status === "complete" ? "var(--pos)" : r.status === "running" ? "var(--info)" : r.status === "failed" ? "var(--neg)" : "var(--ink-3)" }} />
          <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
            {r.id.slice(4, 12)}
          </span>
        </a>
      ))}
      <div className="sb-spacer" />
      <div className="sb-foot">
        <span className="pulse" />
        <span>API · MOCK LLM</span>
      </div>
    </aside>
  );
}

function Topbar({ crumbs, right }) {
  return (
    <div className="topbar">
      <nav className="crumbs">
        {crumbs.map((c, i) => (
          <React.Fragment key={i}>
            {i > 0 && <span className="sep">/</span>}
            {i === crumbs.length - 1 ? <strong>{c}</strong> : <span>{c}</span>}
          </React.Fragment>
        ))}
      </nav>
      <div className="topbar-right">{right}</div>
    </div>
  );
}

function StatusPill({ status }) {
  const map = {
    complete: { cls: "live", label: "Complete" },
    running:  { cls: "run",  label: "Running" },
    failed:   { cls: "fail", label: "Failed" },
    queued:   { cls: "warn", label: "Queued" },
    valid:    { cls: "live", label: "Valid" },
    soft:     { cls: "warn", label: "Soft fail" },
  };
  const m = map[status] || { cls: "", label: status };
  return <span className={`pill ${m.cls}`}><span className="dot" />{m.label}</span>;
}

Object.assign(window, { Sidebar, Topbar, StatusPill, Icon });

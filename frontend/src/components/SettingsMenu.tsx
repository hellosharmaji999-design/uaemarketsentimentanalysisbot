"use client";

import { useEffect, useRef, useState } from "react";
import { useViewPrefs, HeatStyle, MapStyle, LayoutStyle } from "@/lib/prefs";

const HEAT: { id: HeatStyle; label: string }[] = [
  { id: "grid", label: "Grid" },
  { id: "ridgeline", label: "Ridgeline" },
  { id: "smallmult", label: "Small multiples" },
];
const MAP: { id: MapStyle; label: string }[] = [
  { id: "stylized", label: "Stylized" },
  { id: "accurate", label: "Accurate" },
  { id: "abstract", label: "Abstract" },
];
const LAYOUT: { id: LayoutStyle; label: string }[] = [
  { id: "split", label: "Split" },
  { id: "stack", label: "Stacked" },
];

export function SettingsMenu() {
  const { prefs, update } = useViewPrefs();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!open) return;
    const onDocClick = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, [open]);

  return (
    <div ref={ref} style={{ position: "relative" }}>
      <button
        className="btn ghost"
        onClick={() => setOpen((v) => !v)}
        aria-label="View settings"
        title="View settings"
      >
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
             strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
          <circle cx="12" cy="12" r="3" />
          <path d="M19 12c0 .7-.1 1.3-.2 2l2 1.6-2 3.4-2.4-1a7 7 0 0 1-3.4 2L13 22h-2l-.4-2a7 7 0 0 1-3.4-2l-2.4 1-2-3.4 2-1.6c-.1-.7-.2-1.3-.2-2s.1-1.3.2-2L2.8 8.4l2-3.4 2.4 1A7 7 0 0 1 10.6 4L11 2h2l.4 2a7 7 0 0 1 3.4 2l2.4-1 2 3.4-2 1.6c.1.7.2 1.3.2 2z" />
        </svg>
      </button>
      {open && (
        <div
          className="card"
          style={{
            position: "absolute",
            top: "calc(100% + 6px)",
            right: 0,
            width: 240,
            padding: 14,
            zIndex: 20,
            boxShadow: "var(--sh-3)",
            animation: "fadeIn 160ms var(--ease-out)",
          }}
        >
          <RadioGroup
            label="Layout"
            value={prefs.layout}
            options={LAYOUT}
            onChange={(v) => update({ layout: v })}
          />
          <RadioGroup
            label="Heatmap style"
            value={prefs.heatStyle}
            options={HEAT}
            onChange={(v) => update({ heatStyle: v })}
          />
          <RadioGroup
            label="Map style"
            value={prefs.mapStyle}
            options={MAP}
            onChange={(v) => update({ mapStyle: v })}
          />
          <div style={{ borderTop: "1px solid var(--hairline)", margin: "10px 0", paddingTop: 10 }}>
            <label style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8, cursor: "pointer" }}>
              <span style={{ fontSize: 12, color: "var(--ink)" }}>Dark mode</span>
              <input
                type="checkbox"
                checked={prefs.dark}
                onChange={(e) => update({ dark: e.target.checked })}
                style={{ accentColor: "var(--accent)" }}
              />
            </label>
          </div>
        </div>
      )}
    </div>
  );
}

function RadioGroup<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T;
  options: { id: T; label: string }[];
  onChange: (v: T) => void;
}) {
  return (
    <div style={{ marginBottom: 10 }}>
      <div className="eyebrow" style={{ marginBottom: 6, fontSize: 10 }}>{label}</div>
      <div style={{ display: "flex", gap: 4, padding: 3, background: "var(--surface-2)",
                    borderRadius: 6, border: "1px solid var(--hairline)" }}>
        {options.map((o) => (
          <button
            key={o.id}
            onClick={() => onChange(o.id)}
            className="btn"
            style={{
              flex: 1,
              background: value === o.id ? "var(--surface)" : "transparent",
              border: "none",
              boxShadow: value === o.id ? "var(--sh-1)" : "none",
              padding: "5px 8px",
              fontSize: 11,
              justifyContent: "center",
            }}
          >
            {o.label}
          </button>
        ))}
      </div>
    </div>
  );
}

"use client";

import { useEffect, useState } from "react";

export type HeatStyle = "grid" | "ridgeline" | "smallmult";
export type MapStyle = "stylized" | "accurate" | "abstract";
export type LayoutStyle = "split" | "stack";

export type ViewPrefs = {
  dark: boolean;
  layout: LayoutStyle;
  heatStyle: HeatStyle;
  mapStyle: MapStyle;
};

const DEFAULTS: ViewPrefs = {
  dark: false,
  layout: "split",
  heatStyle: "grid",
  mapStyle: "stylized",
};

const KEY = "shory.sim.prefs";

function read(): ViewPrefs {
  if (typeof window === "undefined") return DEFAULTS;
  try {
    const raw = window.localStorage.getItem(KEY);
    if (!raw) return DEFAULTS;
    const parsed = JSON.parse(raw) as Partial<ViewPrefs>;
    return { ...DEFAULTS, ...parsed };
  } catch {
    return DEFAULTS;
  }
}

function applyTheme(dark: boolean) {
  if (typeof document === "undefined") return;
  const html = document.documentElement;
  if (dark) {
    html.setAttribute("data-theme", "dark");
    document.body.classList.add("dark");
  } else {
    html.removeAttribute("data-theme");
    document.body.classList.remove("dark");
  }
}

export function useViewPrefs() {
  const [prefs, setPrefs] = useState<ViewPrefs>(DEFAULTS);
  const [hydrated, setHydrated] = useState(false);

  // Initial read on mount — must run after hydration to avoid SSR mismatch,
  // so we accept the cascading-render warning here.
  useEffect(() => {
    const initial = read();
    applyTheme(initial.dark);
    /* eslint-disable react-hooks/set-state-in-effect */
    setPrefs(initial);
    setHydrated(true);
    /* eslint-enable react-hooks/set-state-in-effect */
  }, []);

  // Persist on change.
  useEffect(() => {
    if (!hydrated) return;
    try {
      window.localStorage.setItem(KEY, JSON.stringify(prefs));
    } catch {
      /* ignore */
    }
    applyTheme(prefs.dark);
  }, [prefs, hydrated]);

  // (lint suppression below applies only to the read-on-mount effect above)

  const update = (patch: Partial<ViewPrefs>) =>
    setPrefs((p) => ({ ...p, ...patch }));

  return { prefs, update, hydrated };
}

"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

const LINKS = [
  { href: "/", label: "New brief" },
  { href: "/runs", label: "Runs" },
  { href: "/lab", label: "Lab" },
];

export function Header() {
  const pathname = usePathname();
  const [useRealLlm, setUseRealLlm] = useState<boolean | null>(null);

  useEffect(() => {
    api
      .health()
      .then((h) => setUseRealLlm(h.use_real_llm))
      .catch(() => setUseRealLlm(null));
  }, []);

  return (
    <header className="border-b border-zinc-200 bg-white">
      <div className="mx-auto flex max-w-6xl items-center gap-6 px-6 py-4">
        <Link href="/" className="text-base font-semibold tracking-tight text-zinc-900">
          UAE Insurance Marketing Simulator
        </Link>
        <nav className="flex gap-1 text-sm">
          {LINKS.map((l) => {
            const active =
              l.href === "/"
                ? pathname === "/"
                : pathname.startsWith(l.href);
            return (
              <Link
                key={l.href}
                href={l.href}
                className={`rounded px-2.5 py-1 ${
                  active
                    ? "bg-zinc-900 text-white"
                    : "text-zinc-700 hover:bg-zinc-100"
                }`}
              >
                {l.label}
              </Link>
            );
          })}
        </nav>
        <span className="ml-auto text-xs">
          {useRealLlm === null ? (
            <span className="text-zinc-400">…</span>
          ) : useRealLlm ? (
            <span className="rounded-full bg-amber-100 px-2.5 py-1 font-medium text-amber-800">
              REAL LLM
            </span>
          ) : (
            <span className="rounded-full bg-emerald-100 px-2.5 py-1 font-medium text-emerald-800">
              MOCK LLM (zero cost)
            </span>
          )}
        </span>
      </div>
    </header>
  );
}

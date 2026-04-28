"use client";

/**
 * Stylized UAE map — four hand-authored emirate paths laid out roughly to
 * scale (Abu Dhabi spans the south/west, Dubai mid-coast, Sharjah and the
 * Northern Emirates curl around the Musandam peninsula).
 *
 * Each emirate is filled by a 0..1 score; the colour ramp goes from cool
 * grey (no signal) through emerald (strong positive). Click handlers fire
 * with the emirate id.
 */

const EMIRATE_PATHS: { id: string; label: string; d: string; labelXY: [number, number] }[] = [
  {
    id: "abu_dhabi",
    label: "Abu Dhabi",
    d: "M 20 200 L 20 300 L 360 300 L 380 240 L 360 200 L 300 175 L 230 165 L 170 150 L 110 175 Z",
    labelXY: [180, 250],
  },
  {
    id: "dubai",
    label: "Dubai",
    d: "M 230 165 L 300 175 L 360 200 L 320 145 L 285 135 L 250 145 Z",
    labelXY: [285, 165],
  },
  {
    id: "sharjah",
    label: "Sharjah",
    d: "M 250 145 L 285 135 L 320 145 L 355 110 L 360 80 L 330 60 L 300 75 L 285 95 Z",
    labelXY: [310, 105],
  },
  {
    id: "northern_emirates",
    label: "Northern Emirates",
    d: "M 300 75 L 330 60 L 360 80 L 400 50 L 410 25 L 380 5 L 340 5 L 310 35 Z",
    labelXY: [365, 35],
  },
];

function colorFor(score: number): string {
  // map score (0..1) onto a cool->warm green ramp; below 0.05 reads grey.
  if (score < 0.05) return "#e4e4e7"; // zinc-200
  const pct = Math.min(1, Math.max(0, score));
  const lightness = 90 - pct * 50; // 90% -> 40%
  const sat = 50 + pct * 30;
  return `hsl(150 ${sat}% ${lightness}%)`;
}

export type UAEMapProps = {
  scoreByEmirate: Record<string, number>;
  selected?: string | null;
  onSelect?: (emirate: string) => void;
  metricLabel?: string;
};

export function UAEMap({
  scoreByEmirate,
  selected,
  onSelect,
  metricLabel = "score",
}: UAEMapProps) {
  return (
    <div className="rounded-lg border border-zinc-200 bg-white p-4">
      <div className="mb-3 flex items-baseline justify-between">
        <h3 className="text-sm font-semibold uppercase tracking-wide text-zinc-700">
          UAE map
        </h3>
        <span className="text-xs text-zinc-500">filled by {metricLabel}</span>
      </div>
      <svg viewBox="0 0 430 320" className="h-64 w-full" role="img" aria-label="UAE emirates">
        {EMIRATE_PATHS.map((p) => {
          const score = scoreByEmirate[p.id] ?? 0;
          const isSelected = selected === p.id;
          return (
            <g
              key={p.id}
              className="cursor-pointer transition-opacity"
              onClick={() => onSelect?.(p.id)}
            >
              <path
                d={p.d}
                fill={colorFor(score)}
                stroke={isSelected ? "#0f172a" : "#71717a"}
                strokeWidth={isSelected ? 2.5 : 1}
                opacity={isSelected ? 1 : 0.95}
              />
              <text
                x={p.labelXY[0]}
                y={p.labelXY[1]}
                textAnchor="middle"
                fontSize="10"
                fontWeight={isSelected ? 700 : 500}
                fill="#27272a"
                pointerEvents="none"
              >
                {p.label}
              </text>
              <text
                x={p.labelXY[0]}
                y={p.labelXY[1] + 12}
                textAnchor="middle"
                fontSize="10"
                fill="#3f3f46"
                pointerEvents="none"
                fontFamily="monospace"
              >
                {score > 0 ? score.toFixed(2) : "—"}
              </text>
            </g>
          );
        })}
      </svg>
      <div className="mt-2 flex items-center gap-2 text-xs text-zinc-500">
        <div className="flex h-3 w-32 overflow-hidden rounded">
          {[0.0, 0.2, 0.4, 0.6, 0.8].map((v) => (
            <div key={v} className="flex-1" style={{ backgroundColor: colorFor(v + 0.1) }} />
          ))}
        </div>
        <span>0</span>
        <span className="ml-auto">1.0</span>
      </div>
    </div>
  );
}
